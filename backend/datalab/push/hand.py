"""Finds hands in single pictures with MediaPipe. Used to learn the colour of the hand, not to follow it."""

from contextlib import contextmanager

import cv2
import numpy as np

from datalab.core.lerobot_io import DatasetError


@contextmanager
def find_hands():
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError as exc:
        raise DatasetError("Install the hands extra first: uv sync --extra hands") from exc

    from datalab.modules.qa_hands import model_path

    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model_path())), num_hands=1
    )
    with vision.HandLandmarker.create_from_options(options) as found:

        def detect(image: np.ndarray) -> list[np.ndarray]:
            """21 points in pixels for every hand in a BGR picture."""
            h, w = image.shape[:2]
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            hands = found.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).hand_landmarks
            return [np.array([[p.x * w, p.y * h] for p in points]) for points in hands]

        yield detect
