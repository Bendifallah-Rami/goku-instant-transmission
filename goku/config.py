"""Tunable settings for the app, shared by every module."""

from dataclasses import dataclass


@dataclass
class Config:
    # Camera
    camera_index: int = 0
    width: int = 1280
    height: int = 720
    fps: int = 30
    mirror: bool = True

    # Gesture detection
    # Fingertips must be within this many face-widths of the forehead.
    forehead_radius: float = 0.45
    # Frames the gesture must be held before it fires (~0.3 s at 30 fps).
    hold_frames: int = 8
    # Seconds to ignore new gestures after a teleport.
    cooldown_s: float = 1.5

    # Segmentation / background
    mask_threshold: float = 0.5
    # How fast the background plate learns from uncovered pixels (0..1).
    background_learn_rate: float = 0.08
    # Clean plate captured with 'b' is saved here and reloaded on start.
    background_path: str = "background.png"

    # Teleport animation length in seconds.
    effect_duration_s: float = 0.5

    # Sound: synthesized by default, or your own WAV files.
    sound: bool = True
    sound_vanish: str = ""
    sound_appear: str = ""

    # Output
    virtual_cam: bool = True
    preview: bool = True
