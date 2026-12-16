//! Deterministic, dependency-free primitives shared by experiment runners.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Window {
    pub start_second: u32,
    pub end_second: u32,
}

impl Window {
    pub fn contains(self, second: u32) -> bool {
        self.start_second <= second && second < self.end_second
    }

    pub fn validate(self, duration: u32) -> Result<(), &'static str> {
        if self.start_second >= self.end_second || self.end_second > duration {
            return Err("window must satisfy 0 <= start < end <= duration");
        }
        Ok(())
    }
}

/// Small, stable xorshift64* generator. A fixed seed always yields the same stream.
#[derive(Debug, Clone)]
pub struct DeterministicRng {
    state: u64,
}

impl DeterministicRng {
    pub fn new(seed: u64) -> Self {
        Self {
            state: if seed == 0 {
                0x9E37_79B9_7F4A_7C15
            } else {
                seed
            },
        }
    }

    pub fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.state = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    /// Returns a value in [0, 1), using the upper 53 random bits.
    pub fn unit_f64(&mut self) -> f64 {
        ((self.next_u64() >> 11) as f64) * (1.0 / ((1_u64 << 53) as f64))
    }
}

pub fn apply_capacity(base: u32, factor: f64) -> Result<u32, &'static str> {
    if base == 0 || !factor.is_finite() || !(0.01..=1.0).contains(&factor) {
        return Err("capacity and factor are outside supported bounds");
    }
    Ok(((base as f64 * factor).floor() as u32).max(1))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn seeded_stream_is_reproducible() {
        let mut left = DeterministicRng::new(42);
        let mut right = DeterministicRng::new(42);
        for _ in 0..100 {
            assert_eq!(left.next_u64(), right.next_u64());
        }
    }

    #[test]
    fn distinct_seeds_diverge() {
        assert_ne!(
            DeterministicRng::new(1).next_u64(),
            DeterministicRng::new(2).next_u64()
        );
    }

    #[test]
    fn window_is_half_open() {
        let window = Window {
            start_second: 3,
            end_second: 7,
        };
        assert!(!window.contains(2));
        assert!(window.contains(3));
        assert!(window.contains(6));
        assert!(!window.contains(7));
        assert!(window.validate(7).is_ok());
    }

    #[test]
    fn rejects_invalid_capacity_factor() {
        assert!(apply_capacity(10, 0.0).is_err());
        assert_eq!(apply_capacity(10, 0.5), Ok(5));
        assert_eq!(apply_capacity(2, 0.01), Ok(1));
    }
}
