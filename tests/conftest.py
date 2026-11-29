import shutil
import subprocess
from pathlib import Path

import pytest

FFMPEG = Path(__file__).parents[1] / "vendor" / "ffmpeg" / "bin" / "ffmpeg.exe"


@pytest.fixture(scope="session")
def _video_cache(tmp_path_factory):
    return tmp_path_factory.mktemp("videos"), {}


@pytest.fixture
def sample_video(_video_cache, tmp_path):
    """30 s, 1280x720, 30 fps, H.264, um quadro-chave exato a cada 2 s."""
    folder, made = _video_cache

    def make(audio: bool = True, name: str = "vod.mp4", size: str = "1280x720") -> Path:
        key = (audio, size)
        if key not in made:
            out = folder / f"{audio}_{size}.mp4"
            cmd = [str(FFMPEG), "-v", "error", "-y",
                   "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration=30"]
            if audio:
                cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=30", "-c:a", "aac"]
            cmd += ["-c:v", "libopenh264", "-b:v", "2M", "-g", "60", "-pix_fmt", "yuv420p",
                    "-force_key_frames", "expr:gte(t,n_forced*2)", str(out)]
            subprocess.run(cmd, check=True, capture_output=True)
            made[key] = out
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(made[key], target)
        return target

    return make
