// Feasibility probe: synthetic fixtures only; not an application or general parser.
use std::{env, error::Error, fs, io::Write};

const PAYLOAD: &[u8] = br#"JiafengProof:{"v":0,"issuer":"synthetic-device-A","event":"synthetic-event-1"}"#;

fn crc32(bytes: &[u8]) -> u32 {
    let mut crc = !0u32;
    for &byte in bytes {
        crc ^= u32::from(byte);
        for _ in 0..8 {
            crc = (crc >> 1) ^ (0xedb88320 & (0u32.wrapping_sub(crc & 1)));
        }
    }
    !crc
}

fn png(input: &[u8]) -> Result<Vec<u8>, Box<dyn Error>> {
    if !input.starts_with(b"\x89PNG\r\n\x1a\n") {
        return Err("not PNG".into());
    }
    let mut pos = 8usize;
    while pos + 12 <= input.len() {
        let len = u32::from_be_bytes(input[pos..pos + 4].try_into()?) as usize;
        let end = pos.checked_add(12).and_then(|n| n.checked_add(len)).ok_or("overflow")?;
        if end > input.len() {
            return Err("truncated chunk".into());
        }
        if crc32(&input[pos + 4..end - 4]) != u32::from_be_bytes(input[end - 4..end].try_into()?) {
            return Err("invalid original CRC".into());
        }
        if &input[pos + 4..pos + 8] == b"IEND" {
            if len != 0 || end != input.len() {
                return Err("unexpected IEND/trailer".into());
            }
            let mut data = b"JiafengProof\0".to_vec();
            data.extend_from_slice(PAYLOAD);
            let mut chunk = b"tEXt".to_vec();
            chunk.extend_from_slice(&data);
            let mut output = input[..pos].to_vec();
            output.extend_from_slice(&(data.len() as u32).to_be_bytes());
            output.extend_from_slice(&chunk);
            output.extend_from_slice(&crc32(&chunk).to_be_bytes());
            output.extend_from_slice(&input[pos..]);
            return Ok(output);
        }
        pos = end;
    }
    Err("no IEND".into())
}

fn jpeg(input: &[u8]) -> Result<Vec<u8>, Box<dyn Error>> {
    if !input.starts_with(b"\xff\xd8") {
        return Err("not JPEG".into());
    }
    let mut pos = 2usize;
    while pos + 4 <= input.len() {
        if input[pos] != 0xff {
            return Err("unexpected JPEG marker".into());
        }
        if input[pos + 1] == 0xda {
            // Keep JFIF/Exif ordering and all original segments/entropy data intact.
            let mut output = input[..pos].to_vec();
            output.extend_from_slice(b"\xff\xfe");
            output.extend_from_slice(&((PAYLOAD.len() + 2) as u16).to_be_bytes());
            output.extend_from_slice(PAYLOAD);
            output.extend_from_slice(&input[pos..]);
            return Ok(output);
        }
        let len = u16::from_be_bytes(input[pos + 2..pos + 4].try_into()?) as usize;
        if len < 2 {
            return Err("invalid segment length".into());
        }
        pos = pos.checked_add(2 + len).ok_or("overflow")?;
    }
    Err("no SOS".into())
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = env::args().collect();
    let mode = args.get(1).ok_or("mode required")?;
    let path = args.get(2).ok_or("input required")?;
    if mode == "ads" {
        if !fs::metadata(path)?.is_file() {
            return Err("base file required".into());
        }
        let stream = format!("{path}:JiafengProof");
        let mut file = fs::OpenOptions::new().write(true).create_new(true).open(&stream)?;
        file.write_all(PAYLOAD)?;
        file.sync_all()?;
        if fs::read(&stream)? != PAYLOAD {
            return Err("ADS readback mismatch".into());
        }
    } else {
        let input = fs::read(path)?;
        let output = match mode.as_str() {
            "png" => png(&input)?,
            "jpeg" => jpeg(&input)?,
            _ => return Err("unknown mode".into()),
        };
        let mut file = fs::OpenOptions::new()
            .write(true).create_new(true).open(args.get(3).ok_or("output required")?)?;
        file.write_all(&output)?;
        file.sync_all()?;
    }
    println!("{mode}: OK (synthetic proof only)");
    Ok(())
}
