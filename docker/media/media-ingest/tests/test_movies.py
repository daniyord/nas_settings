import movies


def test_plan_deletes_the_release_sample(tmp_path):
    for name in ("Movie.2019.1080p.mkv", "sample.mkv", "Movie.2019.1080p.nfo"):
        (tmp_path / name).write_bytes(b"x")
    renames, deletions = movies.plan(str(tmp_path), "Movie.2019.1080p", "Movie (2019) [imdbid-tt1]", own=True)
    assert renames == [("Movie.2019.1080p.mkv", "Movie (2019) [imdbid-tt1].mkv")]
    assert sorted(deletions) == ["Movie.2019.1080p.nfo", "sample.mkv"]


def test_plan_leaves_another_movies_sample_in_a_shared_folder(tmp_path):
    for name in ("Movie.2019.mkv", "Movie.2019-sample.mkv", "Other.2020-sample.mkv"):
        (tmp_path / name).write_bytes(b"x")
    _, deletions = movies.plan(str(tmp_path), "Movie.2019", "Movie (2019) [imdbid-tt1]", own=False)
    assert deletions == ["Movie.2019-sample.mkv"]
