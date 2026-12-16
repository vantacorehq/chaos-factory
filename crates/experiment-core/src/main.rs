use experiment_core::{apply_capacity, DeterministicRng, Window};
use std::env;
use std::process::ExitCode;

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.len() != 4 {
        return Err("usage: experiment-core DURATION START END SEED".into());
    }
    let duration: u32 = args[0].parse().map_err(|_| "DURATION must be a u32")?;
    let start: u32 = args[1].parse().map_err(|_| "START must be a u32")?;
    let end: u32 = args[2].parse().map_err(|_| "END must be a u32")?;
    let seed: u64 = args[3].parse().map_err(|_| "SEED must be a u64")?;
    if duration == 0 || duration > 3600 {
        return Err("DURATION must be between 1 and 3600".into());
    }
    let window = Window {
        start_second: start,
        end_second: end,
    };
    window.validate(duration).map_err(str::to_owned)?;
    let mut rng = DeterministicRng::new(seed);
    let draws: Vec<f64> = (0..5).map(|_| rng.unit_f64()).collect();
    let effective_capacity = apply_capacity(100, 0.75).map_err(str::to_owned)?;
    println!(
        "{{\"duration_seconds\":{},\"window_active_at_start\":{},\"effective_capacity\":{},\"seeded_draws\":[{:.8},{:.8},{:.8},{:.8},{:.8}]}}",
        duration,
        window.contains(start),
        effective_capacity,
        draws[0],
        draws[1],
        draws[2],
        draws[3],
        draws[4]
    );
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("error: {message}");
            ExitCode::from(2)
        }
    }
}
