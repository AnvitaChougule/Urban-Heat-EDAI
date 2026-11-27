import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import fetch_data


class FetchDataTests(unittest.TestCase):
    @patch("scripts.fetch_data.urllib.request.urlopen")
    @patch("scripts.fetch_data.urllib.request.build_opener")
    def test_private_release_asset_uses_token_and_downloads_asset(
        self, build_opener, urlopen
    ):
        release = {"assets": [{"id": 123, "name": "archive.zip"}]}
        urlopen.return_value.__enter__.return_value = io.BytesIO(
            json.dumps(release).encode()
        )
        asset_response = io.BytesIO(b"archive")
        asset_response.headers = {"Content-Length": "7"}
        build_opener.return_value.open.return_value = asset_response

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "archive.zip"
            fetch_data.download_release_asset("archive.zip", destination, "secret")
            self.assertEqual(destination.read_bytes(), b"archive")

        release_request = urlopen.call_args.args[0]
        asset_request = build_opener.return_value.open.call_args.args[0]
        self.assertEqual(release_request.get_header("Authorization"), "Bearer secret")
        self.assertEqual(asset_request.get_header("Authorization"), "Bearer secret")
        self.assertEqual(
            asset_request.get_header("Accept"), "application/octet-stream"
        )

    @patch("scripts.fetch_data.urllib.request.urlopen")
    @patch("scripts.fetch_data.urllib.request.build_opener")
    def test_asset_redirect_is_followed_without_forwarding_token(
        self, build_opener, urlopen
    ):
        release = {"assets": [{"id": 123, "name": "archive.zip"}]}
        urlopen.return_value.__enter__.return_value = io.BytesIO(
            json.dumps(release).encode()
        )
        redirect = HTTPError(
            "https://api.github.com/asset",
            302,
            "Found",
            {"Location": "https://release-assets.github.com/archive"},
            io.BytesIO(),
        )
        build_opener.return_value.open.side_effect = redirect
        asset_response = io.BytesIO(b"archive")
        asset_response.headers = {"Content-Length": "7"}
        urlopen.side_effect = [
            urlopen.return_value,
            asset_response,
        ]

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "archive.zip"
            fetch_data.download_release_asset("archive.zip", destination, "secret")
            self.assertEqual(destination.read_bytes(), b"archive")

        self.assertEqual(urlopen.call_args.args[0], "https://release-assets.github.com/archive")


if __name__ == "__main__":
    unittest.main()
