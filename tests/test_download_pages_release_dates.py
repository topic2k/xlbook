# -*- coding: utf-8 -*-

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _read_download_page(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding='utf-8')


def test_v4_download_page_shows_release_dates_from_file_headers():
    html = _read_download_page('www/v4/index.html')

    assert '.release-date' in html
    assert 'formatReleaseDate' in html
    assert "headers.get('Last-Modified')" in html
    assert 'releaseDateText' in html


def test_archive_download_page_shows_release_dates_from_file_headers():
    html = _read_download_page('www/upd/index.html')

    assert '.release-date' in html
    assert 'formatReleaseDate' in html
    assert "headers.get('Last-Modified')" in html
    assert 'releaseDateText' in html