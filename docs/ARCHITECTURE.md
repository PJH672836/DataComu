# Architecture

```mermaid
flowchart LR
    A["Radio A: PCM → voice filters → FM"]
    C["Radio C: same client"]
    UDP1["UDP: TX sample blocks"]
    M["Channel Server: per-link gain → sum → AWGN"]
    S["Server dashboard: FFT of wideband composite"]
    UDP2["UDP: receiver-specific composite blocks"]
    R["Radio B: band energy → scan / lock / squelch"]
    O["Tuner → FM demodulator → PCM"]
    A --> UDP1
    C --> UDP1
    UDP1 --> M
    M --> S
    M --> UDP2
    UDP2 --> R --> O
```

The server plots a reference composite at unity link gain with a fresh AWGN realization. Each receiver gets a different composite based on its configured path gains, with its own noise realization and its own transmitter excluded. The receiver estimates band energy and a wideband floor from samples. Diagnostic SNR/SINR uses server-side measured powers for each component within the tuned band. The strongest in-band component defines desired power. Diagnostic fields have no role in scan or lock.

Each 10 ms packet carries 480 real samples, encoded as big-endian int16 with 4096 counts per unit to allow composite headroom. Protocol v2 uses a 54-byte header, including sequence, timestamp, tuning and diagnostics. A sample datagram occupies 1014 bytes. Registration and tuning updates share the same UDP socket. TX sequence gaps and late packets are tracked separately from simulated impairments.

The local Phase 2 dashboard uses the same DSP, medium and receiver without UDP. The digital BPSK mode reuses the UDP and medium path, and measures errors from recovered known payload bits in synchronized frames.
