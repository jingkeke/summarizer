import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from rich.console import Console

spinner = Console(stderr=True)  # spinners / errors → stderr
console = Console(highlight=False)  # summary / answers → stdout

DEFAULT_PROMPT = """\
你是一个资深的科技文章总结助手。请用中文总结提供的文章内容。
重点提取：
1. 文章核心主题和结论；
2. 关键的技术原理、架构设计或代码逻辑；
3. 值得关注的创新点或要点；
4. (仅限 macOS) 相关的操作步骤或命令。

请保持客观、精炼，直接输出总结结果，不要输出多余的寒暄语。

在总结的最后，请务必用 <TTS> 和 </TTS> 标签包裹一段一两句话的“语音播报简明版”总结，用来让系统直接朗读。例如：
<TTS>本文主要介绍了如何用大语言模型重构命令行总结工具，核心是移除了多余的LangChain依赖，直接调用llm命令行进行处理。</TTS>\
"""


def _is_url(text: str) -> bool:
    return text.startswith(("http://", "https://"))


def _fetch_url(url: str) -> str:
    import trafilatura

    content = trafilatura.fetch_url(url)
    text = trafilatura.extract(content)
    if not text:
        raise ValueError(f"Could not extract content from {url}")
    return text


def _get_default_model() -> str | None:
    default_model_path = Path.home() / "datasette.llm" / "default_model.txt"
    if default_model_path.exists():
        model = default_model_path.read_text().strip()
        if model:
            return model
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize text or an article at a URL.")
    parser.add_argument("input", nargs="?", default="-", help="Text, URL, or - to read from stdin")
    parser.add_argument(
        "-m",
        "--model",
        default=None,
        help="Override the configured model for this run",
    )
    parser.add_argument(
        "--prompt",
        default=None,
        help="Override the default system prompt",
    )
    parser.add_argument(
        "--ask",
        action="store_true",
        help="Enable follow-up question mode after summarizing",
    )
    args = parser.parse_args()

    # Determine model
    model = args.model or _get_default_model()

    # Determine prompt
    prompt = args.prompt or DEFAULT_PROMPT

    try:
        # Get content
        if args.input == "-":
            if sys.stdin.isatty():
                parser.print_help()
                sys.exit(1)
            content = sys.stdin.read().strip()
        elif _is_url(args.input):
            with spinner.status("Fetching article…", spinner="dots"):
                content = _fetch_url(args.input)
        else:
            content = args.input

        if not content:
            spinner.print("[red]No content to summarize.[/red]")
            sys.exit(1)

        # Write content to temporary file
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".txt", encoding="utf-8") as temp_file:
            temp_file.write(content)
            temp_file_path = temp_file.name

        try:
            # Build llm command
            cmd = ["llm"]
            if model:
                cmd.extend(["-m", model])

            spinner_msg = f"Summarizing using [bold]{model or 'default model'}[/bold]…"

            with spinner.status(spinner_msg, spinner="dots"):
                cmd.extend(["-f", temp_file_path, "--system", prompt])

                # Execute llm command
                result = subprocess.run(cmd, capture_output=True, text=True, check=False)

            if result.returncode != 0:
                spinner.print(f"[red]Error from llm:[/red]\n{result.stderr}")
                sys.exit(result.returncode)

            output = result.stdout
            console.print(output, markup=False)

            # Try to extract <TTS> content and speak it if on macOS
            tts_match = re.search(r"<TTS>(.*?)</TTS>", output, re.DOTALL | re.IGNORECASE)
            if tts_match:
                tts_text = tts_match.group(1).strip()
                if sys.platform == "darwin" and tts_text:
                    try:
                        subprocess.run(["say", tts_text], check=False)
                    except Exception:
                        # Ignore errors from `say`
                        pass

            if args.ask:
                spinner.print("\n[dim]Entering chat mode with llm (Ctrl+C or Ctrl+D to quit)[/dim]")
                chat_cmd = ["llm", "chat", "-c"]
                subprocess.run(chat_cmd)

        finally:
            # Cleanup temp file
            try:
                os.unlink(temp_file_path)
            except OSError:
                pass

    except Exception as e:
        spinner.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
