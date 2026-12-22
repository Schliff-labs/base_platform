"""Is the recording itself sound? Consent, timing, missing or invalid values."""

import numpy as np

from datalab.core.registry import Check, ModuleResult, register


@register
class IngestMeta:
    name = "ingest_meta"
    title = "Ingest"
    stage = "qa"
    sources = ("teleop", "egocentric")
    description = "Consent, dropped frames, invalid sensor values, video length"

    def run(self, episode, ctx) -> ModuleResult:
        flags = []
        details = {"fps": episode.fps, "n_frames": episode.n_frames, "duration_s": round(episode.duration_s, 2)}
        if not episode.consent:
            flags.append("no_consent")
        sig = ctx.signals(episode)
        if sig is not None:
            gaps = np.diff(sig.t) * episode.fps
            details["dropped_frames"] = int(np.sum(np.round(gaps) - 1)) if len(gaps) else 0
            if np.any(np.abs(gaps - 1) > 0.5):
                flags.append("dropped_frames")
            if any(a is not None and not np.isfinite(a).all() for a in (sig.state, sig.action)):
                flags.append("invalid_values")
            for camera in ctx.cameras(episode):
                if abs(ctx.clip(episode, camera).duration * episode.fps - episode.n_frames) > 1.5:
                    flags.append("video_length_mismatch")
                    break
        checks = [
            Check("Consent on record", None, episode.consent),
            Check("Recording complete", None, not set(flags) - {"no_consent"}),
        ]
        return ModuleResult(0.0 if flags else 1.0, flags, checks, details=details)
