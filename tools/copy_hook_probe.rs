// Synthetic, single-threaded research executable: patch only its own CopyFileW IAT slot.
// This is not process injection, a global hook, or a production PE parser.
use std::{env, error::Error, ffi::CStr, fs, io, os::windows::ffi::OsStrExt, path::Path, process::Command, ptr, sync::{atomic::{AtomicUsize, Ordering}, OnceLock}};

type CopyFn = unsafe extern "system" fn(*const u16, *const u16, i32) -> i32;
static ORIGINAL: OnceLock<CopyFn> = OnceLock::new();
static HITS: AtomicUsize = AtomicUsize::new(0);

#[link(name = "kernel32")]
extern "system" {
    fn CopyFileW(source: *const u16, destination: *const u16, fail_if_exists: i32) -> i32;
    fn GetModuleHandleW(name: *const u16) -> *mut u8;
    fn VirtualProtect(address: *mut u8, size: usize, protection: u32, old: *mut u32) -> i32;
    fn GetLastError() -> u32;
    fn SetLastError(error: u32);
}

unsafe extern "system" fn intercepted(source: *const u16, destination: *const u16, fail_if_exists: i32) -> i32 {
    HITS.fetch_add(1, Ordering::SeqCst);
    let result = (ORIGINAL.get().expect("initialized before patch"))(source, destination, fail_if_exists);
    let error = GetLastError();
    // A production callback would enqueue bounded work here, preserving API semantics.
    SetLastError(error);
    result
}

unsafe fn u32_at(base: *const u8, offset: usize) -> u32 {
    ptr::read_unaligned(base.add(offset).cast::<u32>())
}

unsafe fn own_copy_slot() -> Result<*mut usize, Box<dyn Error>> {
    let base = GetModuleHandleW(ptr::null());
    if base.is_null() { return Err("no executable module".into()); }
    let pe = u32_at(base, 0x3c) as usize;
    if u32_at(base, pe) != 0x4550 { return Err("not PE".into()); }
    let optional = pe + 24;
    let magic = ptr::read_unaligned(base.add(optional).cast::<u16>());
    let directories = match magic { 0x20b => optional + 112, 0x10b => optional + 96, _ => return Err("unknown PE kind".into()) };
    let mut descriptor = u32_at(base, directories + 8) as usize;
    let image_size = u32_at(base, optional + 56) as usize;
    let word = size_of::<usize>();
    while descriptor != 0 && descriptor + 20 <= image_size {
        let names = u32_at(base, descriptor) as usize;
        let slots = u32_at(base, descriptor + 16) as usize;
        if names == 0 && slots == 0 { break; }
        if names != 0 {
            for index in 0..4096 {
                let name_offset = names + index * word;
                let slot_offset = slots + index * word;
                if name_offset + word > image_size || slot_offset + word > image_size { break; }
                let name = ptr::read_unaligned(base.add(name_offset).cast::<usize>());
                if name == 0 { break; }
                if name & (1usize << (usize::BITS - 1)) != 0 { continue; }
                if name + 2 >= image_size { return Err("unexpected import name".into()); }
                let symbol = CStr::from_ptr(base.add(name + 2).cast());
                if symbol.to_bytes() == b"CopyFileW" {
                    return Ok(base.add(slot_offset).cast());
                }
            }
        }
        descriptor += 20;
    }
    Err("CopyFileW import slot not found".into())
}

unsafe fn set_slot(slot: *mut usize, value: usize) -> Result<(), Box<dyn Error>> {
    let mut old = 0;
    if VirtualProtect(slot.cast(), size_of::<usize>(), 0x04, &mut old) == 0 {
        return Err(io::Error::last_os_error().into());
    }
    ptr::write_volatile(slot, value);
    let mut ignored = 0;
    if VirtualProtect(slot.cast(), size_of::<usize>(), old, &mut ignored) == 0 {
        return Err(io::Error::last_os_error().into());
    }
    Ok(())
}

struct Hook { slot: *mut usize, original: usize }
impl Drop for Hook {
    fn drop(&mut self) {
        unsafe { let _ = set_slot(self.slot, self.original); }
    }
}

fn wide(path: &Path) -> Vec<u16> {
    path.as_os_str().encode_wide().chain(Some(0)).collect()
}

fn copy(source: &Path, destination: &Path) -> (i32, u32) {
    let source = wide(source);
    let destination = wide(destination);
    unsafe {
        let result = CopyFileW(source.as_ptr(), destination.as_ptr(), 1);
        (result, GetLastError())
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args_os().collect();
    if args.get(1).is_some_and(|arg| arg == "--unhooked-child") {
        let (result, _) = copy(Path::new(&args[2]), Path::new(&args[3]));
        assert_ne!(result, 0, "child copy failed");
        assert_eq!(HITS.load(Ordering::SeqCst), 0);
        return Ok(());
    }
    let root = Path::new(args.get(1).ok_or("existing temporary directory required")?);
    if !root.is_dir() { return Err("temporary directory not found".into()); }
    let source = root.join("synthetic-source.bin");
    let bytes = b"Synthetic copy API probe: no private data.\0\xff";
    let mut input = fs::OpenOptions::new().write(true).create_new(true).open(&source)?;
    io::Write::write_all(&mut input, bytes)?;
    drop(input);
    let missing = root.join("nonexistent.bin");
    let (_, baseline_error) = copy(&missing, &root.join("baseline-failure.bin"));
    assert_eq!(baseline_error, 2);
    let hook = unsafe {
        let slot = own_copy_slot()?;
        let original = ptr::read_volatile(slot);
        ORIGINAL.set(std::mem::transmute::<usize, CopyFn>(original)).map_err(|_| "original already set")?;
        let guard = Hook { slot, original };
        set_slot(slot, intercepted as *const () as usize)?;
        guard
    };
    assert_ne!(copy(&source, &root.join("hooked-copy.bin")).0, 0);
    assert_eq!(HITS.load(Ordering::SeqCst), 1);
    assert_eq!(fs::read(root.join("hooked-copy.bin"))?, bytes);
    let (failure, error) = copy(&missing, &root.join("hooked-failure.bin"));
    assert_eq!(failure, 0);
    assert_eq!(error, baseline_error);
    assert_eq!(HITS.load(Ordering::SeqCst), 2);
    let mut reader = fs::File::open(&source)?;
    let mut writer = fs::OpenOptions::new().write(true).create_new(true).open(root.join("manual-copy.bin"))?;
    io::copy(&mut reader, &mut writer)?;
    drop(writer);
    assert_eq!(HITS.load(Ordering::SeqCst), 2, "manual read/write should bypass this CopyFileW hook");
    assert_eq!(fs::read(root.join("manual-copy.bin"))?, bytes);
    assert!(Command::new(env::current_exe()?).arg("--unhooked-child").arg(&source).arg(root.join("child-copy.bin")).status()?.success());
    assert_eq!(HITS.load(Ordering::SeqCst), 2);
    assert_eq!(fs::read(root.join("child-copy.bin"))?, bytes);
    drop(hook);
    assert_ne!(copy(&source, &root.join("restored-copy.bin")).0, 0);
    assert_eq!(HITS.load(Ordering::SeqCst), 2);
    println!(r#"{{"scope":"own-process IAT only; no watermark or global deployment","copyfilew_intercepted":true,"original_copy_content_preserved":true,"failure_return_and_error_preserved":true,"manual_read_write_bypasses_hook":true,"child_process_not_hooked":true,"hook_restored":true,"hook_hits":2}}"#);
    Ok(())
}
