import argparse
import logging

from .config import CHANNELS, DEFAULT_PORT
from .logging_setup import configure_logging


def run_radio(args):
    from contextlib import ExitStack

    from .audio import VoiceFilter, WavSink, WavSource
    from .dsp import FMModulator
    from .medium import ToneSource
    from .network import PEER_TIMEOUT, RadioLink, ticks
    from .receiver import Receiver
    from .wire import Kind

    receiver = Receiver(args.frequency)
    if args.scan:
        receiver.scan()
    source = WavSource(args.wav) if args.wav else ToneSource(args.tone) if args.tone else None
    voice = VoiceFilter()
    modulator = FMModulator(args.frequency)
    link = RadioLink(args.id, args.host, args.port)
    with ExitStack() as stack:
        stack.callback(link.close)
        sink = WavSink(args.record) if args.record else None
        if sink:
            stack.callback(sink.close)
        try:
            ready = False
            for now in ticks(args.seconds):
                for block in link.receive(now, receiver.center):
                    if not ready:
                        print(f"{args.id} receiving UDP samples", flush=True)
                        ready = True
                    recovered = receiver.process(block)
                    if sink:
                        sink.write(recovered)
                if link.last_received is None or now - link.last_received > PEER_TIMEOUT:
                    if receiver.locked:
                        receiver.tune(receiver.center)
                if source and link.last_received is not None and now - link.last_received <= PEER_TIMEOUT:
                    samples = source.read()
                    if samples is None:
                        source = None
                        link.send(Kind.TX_STOP)
                    else:
                        link.transmit(modulator.process(voice.process(samples)))
                link.report_receiver(now, receiver, transmitting=source is not None)
        except KeyboardInterrupt:
            pass
    logging.info("UDP RX missing=%d reordered/duplicate=%d", link.rx.missing, link.rx.reordered)
    print(f"{args.id} tuned {receiver.center:.0f} Hz, locked={receiver.locked}", flush=True)


def run_digital(args):
    from .digital import Bpsk, BitStats
    from .network import RadioLink, ticks

    modem = Bpsk(args.frequency)
    stats = BitStats()
    link = RadioLink(args.id, args.host, args.port)
    try:
        for now in ticks(args.seconds):
            for block in link.receive(now, args.frequency):
                if args.digital_test == "receive":
                    stats.observe(modem.decode(block))
            if args.digital_test == "send" and link.last_received is not None:
                link.transmit(modem.frame)
    except KeyboardInterrupt:
        pass
    finally:
        link.close()
    if args.digital_test == "receive":
        rate = "unavailable" if stats.ber is None else f"{stats.ber:.3%}"
        print(f"BER {rate} ({stats.errors}/{stats.bits} bits); "
              f"unsynchronized frames={stats.unsynchronized_frames}; UDP gaps={link.rx.missing}")


def main():
    parser = argparse.ArgumentParser(description="Radio Client - simulated RF")
    parser.add_argument('--gui', action='store_true', help='Open the desktop PTT radio')
    parser.add_argument("--id", help="Radio ID, up to 16 alphanumeric characters")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--frequency", type=float, default=CHANNELS[0], help="Virtual Hz")
    parser.add_argument("--scan", action="store_true")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--tone", type=float, help="Transmit an FM-modulating tone in Hz")
    source.add_argument("--wav", help="Transmit a PCM WAV file once")
    source.add_argument("--digital-test", choices=("send", "receive"), help="Known-frame BPSK test")
    parser.add_argument("--record", help="Write recovered PCM to a WAV file")
    parser.add_argument("--list-devices", action="store_true", help="List PortAudio device indices")
    parser.add_argument("--seconds", type=float, help="Exit after this many seconds")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    configure_logging()
    if args.list_devices:
        import sounddevice
        try:
            print(sounddevice.query_devices())
        except sounddevice.PortAudioError as exc:
            parser.exit(2, f"Audio device enumeration failed: {exc}\n")
        return None
    if args.digital_test:
        if not args.id or args.frequency not in CHANNELS or args.gui or args.scan or args.record:
            parser.error("--digital-test requires --id and preset --frequency; use the headless mode")
        try:
            return run_digital(args)
        except (OSError, ValueError) as exc:
            parser.exit(2, f"Radio Client: {exc}\n")
    if args.gui:
        from .radio_panel import run_gui
        return run_gui(args)
    if args.id:
        try:
            run_radio(args)
        except (OSError, ValueError) as exc:
            parser.exit(2, f"Radio Client: {exc}\n")
    else:
        print("Radio Client ready. Specify --id to connect.")


if __name__ == "__main__":
    raise SystemExit(main())
