"""Command line entry point: python -m goku [options]."""

import argparse

from .app import App
from .config import Config


def parse_args(argv=None):
    d = Config()
    p = argparse.ArgumentParser(
        prog="goku",
        description="Vanish from your webcam with Goku's Instant Transmission gesture.",
    )
    p.add_argument("--camera", type=int, default=d.camera_index, help="webcam index (default: %(default)s)")
    p.add_argument("--width", type=int, default=d.width, help="capture width (default: %(default)s)")
    p.add_argument("--height", type=int, default=d.height, help="capture height (default: %(default)s)")
    p.add_argument("--fps", type=int, default=d.fps, help="capture fps (default: %(default)s)")
    p.add_argument("--no-mirror", action="store_true", help="do not flip the image horizontally")
    p.add_argument("--hold", type=int, default=d.hold_frames,
                   help="frames the gesture must be held to trigger (default: %(default)s)")
    p.add_argument("--cooldown", type=float, default=d.cooldown_s,
                   help="seconds between teleports (default: %(default)s)")
    p.add_argument("--radius", type=float, default=d.forehead_radius,
                   help="forehead hit radius in face widths (default: %(default)s)")
    p.add_argument("--background", default=d.background_path,
                   help="file for the saved clean background, '' to disable (default: %(default)s)")
    p.add_argument("--clones", type=int, default=d.clone_count,
                   help="number of clones for the clone sign, 0 to disable (default: %(default)s)")
    p.add_argument("--no-sound", action="store_true", help="mute the teleport sound")
    p.add_argument("--sound-vanish", default="", help="your own WAV file for vanishing")
    p.add_argument("--sound-appear", default="", help="your own WAV file for reappearing")
    p.add_argument("--sound-poof", default="", help="your own WAV file for the clone smoke")
    p.add_argument("--no-vcam", action="store_true", help="preview only, do not start the virtual camera")
    p.add_argument("--no-preview", action="store_true", help="do not open the preview window")
    return p.parse_args(argv)


def config_from_args(args):
    return Config(
        camera_index=args.camera,
        width=args.width,
        height=args.height,
        fps=args.fps,
        mirror=not args.no_mirror,
        hold_frames=args.hold,
        cooldown_s=args.cooldown,
        forehead_radius=args.radius,
        background_path=args.background,
        sound=not args.no_sound,
        sound_vanish=args.sound_vanish,
        sound_appear=args.sound_appear,
        sound_poof=args.sound_poof,
        clone_count=max(0, args.clones),
        virtual_cam=not args.no_vcam,
        preview=not args.no_preview,
    )


def main(argv=None):
    App(config_from_args(parse_args(argv))).run()


if __name__ == "__main__":
    main()
