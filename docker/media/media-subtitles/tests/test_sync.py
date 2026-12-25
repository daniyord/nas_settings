import pytest

import sync

BULGARIAN = "1\n00:00:01,000 --> 00:00:02,000\nЗдравей, как си днес?\n"
ENGLISH = "1\n00:00:01,000 --> 00:00:02,000\nHello, how are you today?\n"


@pytest.mark.parametrize(
    ("offset", "scale", "safe"),
    [
        (7.87, 25 / 23.976, True),
        (-20, 1, True),
        (20.5, 1, False),
        (3, 1.01, False),
        (0.6, 24 / 25, True),
    ],
)
def test_safe_to_fix(offset, scale, safe):
    assert sync.safe_to_fix(offset, scale) is safe


def test_convert_microdvd_uses_the_frame_rate_in_its_header(tmp_path, monkeypatch):
    monkeypatch.setattr(sync, "refresh_video", lambda *a: None)
    video = tmp_path / "Movie (2000) [imdbid-tt1].avi"
    video.write_bytes(b"")
    sub = tmp_path / "Movie (2000) [imdbid-tt1].sub"
    sub.write_bytes("{1}{1}25\n{25}{50}Здравей, как си днес?\n{75}{100}Добре съм.\n".encode("cp1251"))
    assert sync.convert_microdvd(str(sub), str(video))
    srt = (tmp_path / "Movie (2000) [imdbid-tt1].bg.srt").read_text(encoding="utf-8")
    assert "00:00:01,000 --> 00:00:02,000\nЗдравей, как си днес?" in srt
    assert "00:00:03,000 --> 00:00:04,000\nДобре съм." in srt
    # The frame rate line isn't a subtitle; the original is kept aside
    assert "25" not in srt.split("\n\n")[0].splitlines()[-1]
    assert (tmp_path / "Movie (2000) [imdbid-tt1].sub.orig").exists()
    assert not sub.exists()


@pytest.mark.parametrize(
    ("webrtc", "auditok", "state"),
    [
        ((0.2, 1), None, "ok"),
        ((8.4, 1), (-52, 1), "offset"),
        ((42.85, 1.001), None, "offset"),
        # auditok, only when webrtc hears no speech, and only to tell a subtitle in sync
        (None, (-0.48, 1), "ok"),
        (None, (59.86, 25 / 23.976), "failed"),
        (None, None, "failed"),
    ],
)
def test_align_trusts_auditok_only_when_webrtc_hears_nothing(monkeypatch, tmp_path, webrtc, auditok, state):
    found = {"webrtc": webrtc, "auditok": auditok}
    monkeypatch.setattr(sync, "run_check", lambda video, subtitle, out, vad: (found[vad], "no speech"))
    assert sync.align("v.mkv", "s.srt", str(tmp_path / "s.srt"))[0] == state


@pytest.mark.parametrize(
    ("tracks", "expected"),
    [
        # The voice-over of the first track is late; the subtitle follows the original in the second
        ([(0.0, 0.19), (-2.88, 0.30)], (-2.88, 1)),
        ([(0.1, 0.35), (12.0, 0.05)], (0.1, 1)),
        ([None, (1.5, 0.2)], (1.5, 1)),
        ([(1.5, 0.2)], (1.5, 1)),
        ([None, None], None),
    ],
)
def test_run_check_takes_the_track_the_subtitle_follows_best(monkeypatch, tmp_path, tracks, expected):
    def check_track(video, subtitle, out, vad, track):
        if not tracks[track]:
            return None, f"no speech in {track}"
        offset, correlation = tracks[track]
        with open(out, "w") as f:
            f.write(str(offset))
        return {"offset_seconds": offset, "framerate_scale_factor": 1, "correlation": correlation}, None

    monkeypatch.setattr(sync, "audio_tracks", lambda video: len(tracks))
    monkeypatch.setattr(sync, "check_track", check_track)
    out = tmp_path / "s.srt"
    found, error = sync.run_check("v.mkv", "s.srt", str(out), "webrtc")
    assert found == expected
    if expected:
        # Only the chosen track's aligned copy is left
        assert [p.name for p in tmp_path.iterdir()] == ["s.srt"]
        assert out.read_text() == str(expected[0])
    else:
        assert error == "no speech in 0"
        assert not list(tmp_path.iterdir())
