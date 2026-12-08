import argparse
import json
import time
from collections import Counter
from dataclasses import dataclass

import mido
import serial


@dataclass
class NoteEvent:
    timestamp: float
    solenoid: int
    duration: int
    note: int
    velocity: int


def load_config(path):
    with open(path, "r") as file:
        return json.load(file)


def get_pulse_duration(velocity, config):
    if not config["velocity_control"]:
        return config["pulse_ms"]

    minimum = config["min_pulse_ms"]
    maximum = config["max_pulse_ms"]

    return round(minimum + (maximum - minimum) * velocity / 127)


def get_water_delay(solenoid, config):
    delays = config.get("solenoid_delay_ms", {})

    return delays.get(str(solenoid), config["water_delay_ms"]) / 1000.0


def load_midi(path, config):
    midi = mido.MidiFile(path)

    mapping = {int(note): solenoid for note, solenoid in config["note_mapping"].items()}

    events = []
    unmapped = Counter()
    timestamp = 0.0

    # Iterating over MidiFile merges tracks and converts
    # MIDI delta ticks to seconds, accounting for tempo.
    for msg in midi:
        timestamp += msg.time / config["playback_speed"]

        if msg.type != "note_on" or msg.velocity == 0:
            continue

        channel = config["channel"]

        if channel is not None and msg.channel != channel:
            continue

        note = msg.note + config["transpose"]

        if note not in mapping:
            unmapped[note] += 1
            continue

        solenoid = mapping[note]

        duration = get_pulse_duration(msg.velocity, config)

        duration = max(20, min(duration, 250))

        # Fire early so water reaches the key on time.
        trigger_time = timestamp - get_water_delay(solenoid, config)

        events.append(
            NoteEvent(
                timestamp=trigger_time,
                solenoid=solenoid,
                duration=duration,
                note=note,
                velocity=msg.velocity,
            )
        )

    events.sort(key=lambda event: event.timestamp)

    # Shift the timeline if a valve needs to fire
    # before the nominal beginning of the song.
    if events:
        offset = max(0.0, -events[0].timestamp)

        for event in events:
            event.timestamp += offset

    if unmapped:
        print("Unmapped MIDI notes:")
        for note, count in sorted(unmapped.items()):
            print(f"  Note {note}: {count} occurrences")

    return events


def filter_events(events, config):
    """Skip notes that a valve cannot physically repeat."""
    available_at = {}
    filtered = []
    skipped = 0

    rest_time = config["rest_ms"] / 1000.0

    for event in events:
        ready_time = available_at.get(event.solenoid, float("-inf"))

        if event.timestamp < ready_time:
            skipped += 1
            continue

        filtered.append(event)

        available_at[event.solenoid] = (
            event.timestamp + event.duration / 1000.0 + rest_time
        )

    print(f"Skipped overlapping valve events: {skipped}")

    return filtered


def connect_esp32(port, baud_rate):
    connection = serial.Serial(port, baud_rate, timeout=0.2, write_timeout=1)

    # Opening the serial port may reset the ESP32.
    time.sleep(2)
    connection.reset_input_buffer()

    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:
        connection.write(b"PING\n")

        response = connection.readline().decode(errors="ignore").strip()

        if response == "READY":
            print("ESP32 connected")
            return connection

    connection.close()
    raise RuntimeError("ESP32 did not respond")


def wait_until(target):
    while True:
        remaining = target - time.perf_counter()

        if remaining <= 0:
            return

        time.sleep(min(remaining, 0.005))


def play_midi(connection, events):
    start_time = time.perf_counter() + 0.1

    for event in events:
        wait_until(start_time + event.timestamp)

        command = f"PLAY {event.solenoid} {event.duration}\n"

        connection.write(command.encode())

        print(
            f"{event.timestamp:7.3f}s | "
            f"Note {event.note:3d} | "
            f"Valve {event.solenoid:2d} | "
            f"{event.duration:3d} ms"
        )

        # Read warnings without waiting for a response.
        if connection.in_waiting:
            response = connection.read(connection.in_waiting).decode(errors="ignore")

            if response.strip():
                print(response.strip())

    # Allow the final solenoid pulses to finish.
    if events:
        end_time = max(event.timestamp + event.duration / 1000.0 for event in events)

        wait_until(start_time + end_time)


def main():
    parser = argparse.ArgumentParser(description="Water solenoid MIDI player")

    parser.add_argument("midi_file")
    parser.add_argument("--port")
    parser.add_argument("--config", default="config.json")

    parser.add_argument("--speed", type=float)
    parser.add_argument("--transpose", type=int)
    parser.add_argument("--pulse", type=int)
    parser.add_argument("--channel", type=int)
    parser.add_argument("--water-delay", type=float)

    parser.add_argument("--velocity", action="store_true")

    parser.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()
    config = load_config(args.config)

    overrides = {
        "playback_speed": args.speed,
        "transpose": args.transpose,
        "pulse_ms": args.pulse,
        "channel": args.channel,
        "water_delay_ms": args.water_delay,
    }

    for key, value in overrides.items():
        if value is not None:
            config[key] = value

    if args.velocity:
        config["velocity_control"] = True

    if config["playback_speed"] <= 0:
        parser.error("Playback speed must be positive")

    if config["rest_ms"] < 50:
        parser.error("Rest time must be at least 50 ms")

    if not args.port and not args.dry_run:
        parser.error("--port is required for playback")

    events = load_midi(args.midi_file, config)
    events = filter_events(events, config)

    print(f"Playable events: {len(events)}")

    if not events:
        print("No playable notes found")
        return

    if args.dry_run:
        for event in events:
            print(event)
        return

    connection = connect_esp32(args.port, config["baud_rate"])

    try:
        play_midi(connection, events)

    except KeyboardInterrupt:
        print("\nPlayback interrupted")

    finally:
        try:
            connection.write(b"STOP\n")
            connection.flush()
        finally:
            connection.close()

    print("Playback finished")


if __name__ == "__main__":
    main()
