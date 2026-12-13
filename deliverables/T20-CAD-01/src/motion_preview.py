"""Render a portable PNG sequence from the linked motion scene."""

import argparse
from pathlib import Path
import sys
import bpy


def render(start, end, width, samples, directory):
    sc = bpy.data.scenes["04 | Motion • teardown"]
    if not (sc.frame_start <= start <= end <= sc.frame_end and width >= 256 and samples > 0):
        raise ValueError("Use frames within 1–168, a width of at least 256 and positive samples")
    directory.mkdir(exist_ok=True, parents=True)
    bpy.context.window.scene = sc
    sc.render.resolution_x = width
    sc.render.resolution_y = 2 * round(width * 0.32)
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 3
    sc.render.use_persistent_data = True
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    for n in range(start, end + 1):
        sc.frame_set(n)
        sc.render.filepath = str(directory.resolve() / f"motion-{n:03}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=168)
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=10)
    opts = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    render(opts.start, opts.end, opts.width, opts.samples, opts.out)
