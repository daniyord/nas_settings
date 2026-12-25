# Run by sync.py in its own low-priority process: aligns a subtitle to the speech in one sound track (from 0) of the
# video, found by the given voice detector (webrtc or auditok), writes the aligned copy to the output path and prints
# the result as the last line, after ffsubsync's own log
import json
import sys

import numpy as np
from ffsubsync import ffsubsync
from ffsubsync.aligners import MaxScoreAligner

correlation = 0.0


class CorrelatingAligner(MaxScoreAligner):
    """Also measures how well the subtitle follows the speech, from -1 to 1. ffsubsync's own score counts matching
    silence too, so it can't be compared between a track full of speech and a quiet one."""

    def fit(self, refstring, subpipes):
        self.speech = np.asarray(refstring, dtype=float)
        return super().fit(refstring, subpipes)

    def transform(self, *_):
        global correlation
        (score, offset), pipe = super().transform()
        shown = np.asarray(pipe.transform(self.srtin), dtype=float)
        speech = self.speech[max(offset, 0) :]
        shown = shown[max(-offset, 0) :]
        length = min(len(speech), len(shown))
        speech, shown = speech[:length], shown[:length]
        if length and speech.std() and shown.std():
            correlation = float(np.corrcoef(speech, shown)[0, 1])
        return (score, offset), pipe


ffsubsync.MaxScoreAligner = CorrelatingAligner
video, subtitle, output, vad, track = sys.argv[1:6]
args = [video, "-i", subtitle, "-o", output, "--vad", vad, "--reference-stream", f"a:{track}"]
result = ffsubsync.run(ffsubsync.make_parser().parse_args(args))
keys = ("offset_seconds", "framerate_scale_factor", "sync_was_successful")
print("RESULT " + json.dumps({k: result[k] for k in keys} | {"correlation": correlation}), flush=True)
