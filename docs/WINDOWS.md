# Windows setup and troubleshooting

Use 64-bit Python 3.14 with the Windows lock, or Python 3.12+ with the unpinned requirements. From the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-win-py314.lock.txt
.\.venv\Scripts\python -m pytest -q
.\scripts\Start-Server.ps1
.\scripts\Start-Radio.ps1 --id B
```

The direct module commands in the README also work if PowerShell execution policy blocks local scripts. The application uses Qt Widgets from PySide6 Essentials.

| Symptom | Check |
| --- | --- |
| Waiting for server | Start the dashboard server and match the port. For LAN, bind to `0.0.0.0` and enter the server's private IP on the client. Check the Windows private-network firewall and Wi-Fi client isolation. |
| Client never appears | Use a unique alphanumeric ID of at most 16 characters. After an ungraceful disconnect, wait for the old registration to expire. |
| Port is already in use | Stop the other server or select another UDP port on the server and every client. |
| PortAudio reports a device error | Run `python -m radio_sim.client --list-devices` and enter a device index. Disable playback to connect without speakers, and choose PCM WAV or Test tone if a microphone is unavailable. |
| PTT has no effect | Hold PTT while the client shows UDP active. Confirm the source and watch for an error in the radio panel. |
| Audio drops or warbles | Compare UDP gaps with SNR/SINR. Check for a second transmitter, high AWGN, or a long virtual link. Try a less congested LAN if UDP gaps increase. |
| Local tests time out in a restricted environment | Permit UDP loopback for the test process. The DSP-only tests are in `test_dsp.py`, `test_local.py` and `test_environment.py`. |

See the [rehearsal guide](DEMO.md) for the three-PC sequence.
