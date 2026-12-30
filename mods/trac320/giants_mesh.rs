//! Bridge between the scene builder and Feldwerk's ordinary shapes container.
//! Only requested mesh records are exported. No original container is modified.
#[allow(dead_code)]
#[path = "../../src/shapes/codec.rs"]
mod codec;

use anyhow::{Context, Result, ensure};
use std::collections::BTreeSet;
use std::io::{self, Read, Write};
use std::{env, fs};

fn main() -> Result<()> {
    let mut args = env::args().skip(1);
    let command = args.next().context("missing command")?;
    let path = args.next().context("missing shapes file")?;
    match command.as_str() {
        "read" => {
            let mut ids = args
                .map(|s| s.parse::<u32>())
                .collect::<Result<BTreeSet<_>, _>>()?;
            let src = fs::read(path)?;
            let (&[7, 0, seed, 0], bytes) = src.split_first_chunk::<4>().context("header")? else {
                anyhow::bail!("Expected LS22 geometry (v7)")
            };
            let mut input = codec::Container::new(bytes, seed);
            let mut output = io::stdout().lock();
            for _ in 0..input.word()? {
                let kind = input.word()?;
                let size = input.word()? as usize;
                let mut field = input.field(size)?;
                if kind != 1 {
                    continue;
                }
                let data = field.bytes()?;
                let n = u32::from_le_bytes(*data.first_chunk().context("mesh label")?) as usize;
                let at = 4 + n.next_multiple_of(4);
                let (id, payload) = data
                    .get(at..)
                    .and_then(|b| b.split_first_chunk::<4>())
                    .context("shape ID")?;
                if ids.remove(&u32::from_le_bytes(*id)) {
                    output.write_all(id)?;
                    output.write_all(&u32::try_from(payload.len())?.to_le_bytes())?;
                    output.write_all(payload)?;
                }
            }
            ensure!(
                input.remaining() == 0 && ids.is_empty(),
                "Missing shape IDs {ids:?}"
            );
        }
        "write" => {
            let mut bytes = vec![];
            io::stdin().read_to_end(&mut bytes)?;
            let mut data = bytes.as_slice();
            let mut records = vec![];
            while !data.is_empty() {
                let (size, rest) = data.split_first_chunk::<4>().context("record header")?;
                let (record, rest) = rest
                    .split_at_checked(u32::from_le_bytes(*size) as usize)
                    .context("record")?;
                records.push((1, record));
                data = rest;
            }
            ensure!(!records.is_empty());
            fs::write(path, codec::write_container(10, 12, &records)?)?;
        }
        _ => anyhow::bail!("Unknown command {command}"),
    }
    Ok(())
}
