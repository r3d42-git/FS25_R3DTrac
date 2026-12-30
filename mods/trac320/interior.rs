//! Edit only the weather surfaces selected on the assembled vehicle.
#[allow(dead_code)]
#[path = "../../src/shapes/codec.rs"]
mod codec;

use anyhow::{Context, Result, ensure};
use std::fs;

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let command = args.next().context("missing command")?;
    let write = match command.as_str() {
        "weather-read" => false,
        "weather-install" => true,
        _ => anyhow::bail!("unknown geometry command: {command}"),
    };
    let path = args.next().context("missing model")?;
    let mut expected = args
        .map(|s| s.parse::<u32>())
        .collect::<Result<Vec<_>, _>>()?;
    expected.sort_unstable();
    ensure!(!expected.is_empty());
    let source = fs::read(&path)?;
    let (&[10, 0, seed, 0], payload) = source.split_first_chunk::<4>().context("header")? else {
        anyhow::bail!("Expected ordinary v10 geometry")
    };
    let mut stream = codec::Container::new(payload, seed);
    let count = stream.word()?;
    let mut records = Vec::new();
    let mut changed = Vec::new();
    for _ in 0..count {
        let kind = stream.word()?;
        let size = stream.word()? as usize;
        let mut data = stream.field(size)?.bytes()?;
        if kind == 1 {
            let at = 4 + (u32::from_le_bytes(data[..4].try_into()?) as usize).next_multiple_of(4);
            let id = u32::from_le_bytes(data[at..at + 4].try_into()?);
            if expected.contains(&id) {
                changed.push(id);
                let name = format!("weather-{id}.bin");
                if write {
                    data.truncate(at + 4);
                    data.extend(fs::read(name)?);
                } else {
                    fs::write(name, &data[at + 4..])?;
                }
            }
        }
        records.push((kind, data));
    }
    changed.sort_unstable();
    ensure!(stream.remaining() == 0 && changed == expected);
    if write {
        fs::write(path, codec::write_container(10, seed, &records)?)?;
    }
    Ok(())
}
