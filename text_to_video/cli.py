"""CLI entry point and pipeline orchestration."""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .llm import generate_scene, fix_code
from .renderer import Renderer, RenderResult, REPO_ROOT
from .player import play_video


def main():
    parser = argparse.ArgumentParser(
        description="Generate a manim video from a text description."
    )
    parser.add_argument(
        "input",
        help="Path to a .txt file or a quoted description string.",
    )
    parser.add_argument(
        "--no-play",
        action="store_true",
        help="Skip auto-playing the video after rendering.",
    )
    parser.add_argument(
        "-o", "--output",
        help="Output directory name (default: timestamped).",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Print the plan and generated code.",
    )
    args = parser.parse_args()

    # Read input — treat as file path only if it looks like one and exists
    try:
        input_path = Path(args.input)
        is_file = len(args.input) < 260 and input_path.is_file()
    except OSError:
        is_file = False

    if is_file:
        description = input_path.read_text().strip()
    else:
        description = args.input

    if not description:
        print("Error: empty description.", file=sys.stderr)
        sys.exit(1)

    # Create output directory
    if args.output:
        output_dir = REPO_ROOT / "output" / args.output
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = REPO_ROOT / "output" / stamp

    renderer = Renderer(output_dir)
    print(f"Output: {output_dir}")

    # Step 1: Generate plan + code in a single LLM call
    print("[1/3] Generating scene plan and code...")
    plan, code = generate_scene(description)
    renderer.save_plan(plan)
    if args.verbose:
        print("\n--- PLAN ---")
        print(plan)
        print("--- END PLAN ---\n")
        print("--- CODE ---")
        print(code)
        print("--- END CODE ---\n")

    # Step 2: Render with retry
    result = RenderResult(success=False, video_path=None, error_msg="")
    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        print(f"[2/3] Rendering (attempt {attempt}/{max_attempts})...")
        scene_file = renderer.write_scene(code, attempt)
        result = renderer.render(scene_file)

        if result.success:
            print(f"  Render succeeded! Video: {result.video_path}")
            break

        print(f"  Render failed. Error:\n{result.error_msg[:500]}")
        if attempt < max_attempts:
            print("  Asking LLM to fix the code...")
            code = fix_code(code, result.error_msg)
            if args.verbose:
                print(f"\n--- FIXED CODE (attempt {attempt + 1}) ---")
                print(code)
                print("--- END FIXED CODE ---\n")

    if not result.success:
        print(
            f"\nFailed to render after {max_attempts} attempts.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Step 3: Play
    if not args.no_play and result.video_path:
        print("[3/3] Opening video...")
        play_video(result.video_path)
    elif result.video_path:
        print(f"[3/3] Video saved at: {result.video_path}")

    print("Done.")
