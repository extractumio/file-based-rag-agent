"""
Claude Code Agent SDK - RAG Agent Script.

This script demonstrates how to use the Claude Agent SDK to run an AI agent
that can interact with files and execute commands. It features comprehensive
logging with both text console output and JSONL conversation history.
"""

import argparse
import asyncio
import json
import logging
import os
import shutil
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, TypedDict

import colorlog
from dotenv import load_dotenv

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    Message,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    query,
)


# =============================================================================
# Constants
# =============================================================================

# Directories and files
SESSIONS_DIR_NAME: str = "sessions"
LOGS_DIR_NAME: str = "logs"
SESSION_LOG_FILENAME: str = "session.log"
JSONL_FILENAME: str = "conversation.jsonl"
DEFAULT_TASK_FILE: str = "task.md"

# Claude native transcript location
CLAUDE_PROJECTS_DIR: Path = Path.home() / ".claude" / "projects"

# Environment variables
ENV_API_KEY: str = "ANTHROPIC_API_KEY"

# Logging configuration
LOGGER_NAME: str = "claude_agent"
LOG_ENCODING: str = "utf-8"
LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
LOG_TIMESTAMP_FORMAT: str = "%Y%m%d_%H%M%S"

LOG_FORMAT_FILE: str = "%(asctime)s - %(levelname)s - %(message)s"
LOG_FORMAT_CONSOLE: str = "%(log_color)s%(levelname)s%(reset)s: %(message)s"

# Colorlog color configuration
LOG_COLORS: dict[str, str] = {
    "DEBUG": "cyan",
    "INFO": "green",
    "WARNING": "yellow",
    "ERROR": "red",
    "CRITICAL": "red,bg_white",
}

# Agent configuration
DEFAULT_MAX_TURNS: int = 50
DEFAULT_MAX_BUDGET_USD: float = 10.0  # 10 USD
DEFAULT_MODEL: str = "claude-sonnet-4-5"
# Available models:
# - "claude-sonnet-4-5"         # Fast, capable (default)

# Permission modes configuration
# Available modes and their descriptions
PERMISSION_MODES: dict[str, str] = {
    "default": "CLI prompts for dangerous tools",
    "acceptEdits": "Auto-accept file edits",
    "plan": "Planning mode - no execution",
    "bypassPermissions": "Allow all tools (use with caution)",
}
DEFAULT_PERMISSION_MODE: str = "acceptEdits"

# Display configuration
LOG_PREVIEW_LENGTH: int = 200
PROMPT_PREVIEW_LENGTH: int = 100
SEPARATOR_LENGTH: int = 50
SEPARATOR_CHAR: str = "="
COST_DECIMAL_PLACES: int = 4

# Error messages
ERROR_API_KEY_MISSING: str = """
ANTHROPIC_API_KEY not found in environment variables.
Please ensure it is set in your .env file.
"""

ERROR_TASK_FILE_NOT_FOUND: str = """
Task file not found: {task_file}
Please create the file or specify a different task file with --task-file.
"""

ERROR_TASK_FILE_EMPTY: str = """
Task file is empty: {task_file}
Please add a task description to the file.
"""


# =============================================================================
# Type Definitions
# =============================================================================

class AgentResultSummary(TypedDict, total=False):
    """Type definition for agent execution result summary."""

    prompt: str
    messages: list[dict[str, Any]]
    total_cost_usd: float
    num_turns: int
    success: bool
    session_id: str
    error: str


# =============================================================================
# Session Manager
# =============================================================================

@dataclass
class SessionConfig:
    """Configuration for a session."""

    session_id: str
    session_dir: Path
    log_file: Path
    jsonl_file: Path
    created_at: datetime = field(default_factory=datetime.now)


class SessionManager:
    """Manages session directories and logging configuration."""

    def __init__(
        self,
        sessions_base_dir: Path,
        logs_base_dir: Path,
        session_id: str | None = None,
    ) -> None:
        """
        Initialize session manager.

        Args:
            sessions_base_dir: Base directory for all sessions.
            logs_base_dir: Base directory for log files.
            session_id: Optional session ID. If None, generates a unique one.
        """
        self.sessions_base_dir: Path = sessions_base_dir
        self.logs_base_dir: Path = logs_base_dir
        self.session_id: str = session_id or self._generate_session_id()
        self.config: SessionConfig = self._create_session_config()

    def _generate_session_id(self) -> str:
        """Generate a unique session ID with timestamp and UUID."""
        timestamp: str = datetime.now().strftime(LOG_TIMESTAMP_FORMAT)
        short_uuid: str = uuid.uuid4().hex[:8]
        return f"{timestamp}_{short_uuid}"

    def _create_session_config(self) -> SessionConfig:
        """Create session configuration and directories."""
        session_dir: Path = self.sessions_base_dir / self.session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        self.logs_base_dir.mkdir(parents=True, exist_ok=True)

        # Log file goes under logs/ with session_id in the filename
        log_file: Path = self.logs_base_dir / f"{self.session_id}.log"

        return SessionConfig(
            session_id=self.session_id,
            session_dir=session_dir,
            log_file=log_file,
            jsonl_file=session_dir / JSONL_FILENAME,
        )

    def copy_claude_transcript(self, claude_session_id: str) -> Path | None:
        """
        Copy Claude's native JSONL transcript to the session directory.

        Claude stores transcripts in ~/.claude/projects/<project>/sessions/<session_id>.jsonl

        Args:
            claude_session_id: The session ID returned by Claude Agent SDK.

        Returns:
            Path to the copied transcript, or None if not found.
        """
        if not CLAUDE_PROJECTS_DIR.exists():
            return None

        # Search for the transcript file in any project directory
        for project_dir in CLAUDE_PROJECTS_DIR.iterdir():
            if not project_dir.is_dir():
                continue

            sessions_dir: Path = project_dir / "sessions"
            if not sessions_dir.exists():
                continue

            transcript_file: Path = sessions_dir / f"{claude_session_id}.jsonl"
            if transcript_file.exists():
                dest_file: Path = self.config.session_dir / "claude_transcript.jsonl"
                shutil.copy2(transcript_file, dest_file)
                return dest_file

        return None


# =============================================================================
# JSONL Logger
# =============================================================================

class JSONLLogger:
    """Logger that writes messages in JSONL format."""

    def __init__(self, jsonl_file: Path) -> None:
        """
        Initialize JSONL logger.

        Args:
            jsonl_file: Path to the JSONL output file.
        """
        self.jsonl_file: Path = jsonl_file
        self._file_handle = open(jsonl_file, "w", encoding=LOG_ENCODING)

    def log_message(self, message: Message, extracted_text: str) -> None:
        """
        Log a message to the JSONL file.

        Args:
            message: The message object from Claude Agent SDK.
            extracted_text: Human-readable text extracted from the message.
        """
        timestamp: str = datetime.now().isoformat()
        entry: dict[str, Any] = {
            "timestamp": timestamp,
            "type": type(message).__name__,
            "content": extracted_text,
        }

        # Add type-specific fields
        if isinstance(message, AssistantMessage):
            entry["model"] = message.model
            entry["content_blocks"] = self._serialize_content_blocks(message.content)
        elif isinstance(message, ResultMessage):
            entry["total_cost_usd"] = message.total_cost_usd
            entry["num_turns"] = message.num_turns
            entry["session_id"] = message.session_id
            entry["is_error"] = message.is_error
            entry["duration_ms"] = message.duration_ms
            entry["usage"] = message.usage
        elif isinstance(message, SystemMessage):
            entry["subtype"] = message.subtype
            entry["data"] = message.data

        self._file_handle.write(json.dumps(entry) + "\n")
        self._file_handle.flush()

    def _serialize_content_blocks(
        self, content: list[Any]
    ) -> list[dict[str, Any]]:
        """Serialize content blocks to dictionaries."""
        blocks: list[dict[str, Any]] = []
        for block in content:
            if isinstance(block, TextBlock):
                blocks.append({"type": "text", "text": block.text})
            elif isinstance(block, ToolUseBlock):
                blocks.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
            elif isinstance(block, ToolResultBlock):
                blocks.append({
                    "type": "tool_result",
                    "tool_use_id": block.tool_use_id,
                    "content": block.content,
                    "is_error": block.is_error,
                })
        return blocks

    def log_summary(self, result: AgentResultSummary) -> None:
        """Log final execution summary."""
        entry: dict[str, Any] = {
            "timestamp": datetime.now().isoformat(),
            "type": "ExecutionSummary",
            "summary": {
                "prompt": result.get("prompt", ""),
                "success": result.get("success", False),
                "total_cost_usd": result.get("total_cost_usd", 0.0),
                "num_turns": result.get("num_turns", 0),
                "session_id": result.get("session_id", ""),
                "error": result.get("error"),
            },
        }
        self._file_handle.write(json.dumps(entry) + "\n")
        self._file_handle.flush()

    def close(self) -> None:
        """Close the JSONL file handle."""
        if self._file_handle:
            self._file_handle.close()


# =============================================================================
# Logging Setup
# =============================================================================

def _create_file_handler(log_file: Path) -> logging.FileHandler:
    """Create and configure file handler for logging."""
    handler: logging.FileHandler = logging.FileHandler(
        log_file, encoding=LOG_ENCODING
    )
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(
        logging.Formatter(LOG_FORMAT_FILE, datefmt=LOG_DATE_FORMAT)
    )
    return handler


def _create_console_handler() -> logging.StreamHandler:
    """Create and configure colored console handler for logging."""
    handler: logging.StreamHandler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.INFO)
    handler.setFormatter(
        colorlog.ColoredFormatter(LOG_FORMAT_CONSOLE, log_colors=LOG_COLORS)
    )
    return handler


def setup_logging(log_file: Path) -> logging.Logger:
    """
    Configure logging to output to both console and log file.

    Args:
        log_file: Path to the log file.

    Returns:
        Configured logger instance.
    """
    logger: logging.Logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)

    # Clear existing handlers to avoid duplicates
    logger.handlers.clear()

    logger.addHandler(_create_file_handler(log_file))
    logger.addHandler(_create_console_handler())

    logger.info(f"Logging initialized. Log file: {log_file}")

    return logger


# =============================================================================
# Message Processing
# =============================================================================

def _format_tool_use(block: ToolUseBlock) -> str:
    """Format a tool use block as a readable string."""
    return f"[Tool: {block.name}] Input: {block.input}"


def _format_result(message: ResultMessage) -> str:
    """Format a result message as a readable string."""
    cost: float = message.total_cost_usd or 0.0
    return f"[Result] Cost: ${cost:.{COST_DECIMAL_PLACES}f}, Turns: {message.num_turns}"


def _format_system(message: SystemMessage) -> str:
    """Format a system message as a readable string."""
    return f"[System: {message.subtype}] {message.data}"


def extract_text_from_message(message: Message) -> str:
    """
    Extract text content from a message object.

    Args:
        message: A message from the Claude agent.

    Returns:
        Human-readable string representation of the message.
    """
    if isinstance(message, AssistantMessage):
        texts: list[str] = []
        for block in message.content:
            if isinstance(block, TextBlock):
                texts.append(block.text)
            elif isinstance(block, ToolUseBlock):
                texts.append(_format_tool_use(block))
        return "\n".join(texts)

    if isinstance(message, ResultMessage):
        return _format_result(message)

    if isinstance(message, SystemMessage):
        return _format_system(message)

    return str(message)


# =============================================================================
# Agent Execution
# =============================================================================

def _validate_api_key() -> None:
    """Validate that the API key is available in environment."""
    api_key: str | None = os.getenv(ENV_API_KEY)
    if not api_key:
        raise ValueError(ERROR_API_KEY_MISSING.strip())


def _create_agent_options(model: str) -> ClaudeAgentOptions:
    """
    Create and return agent options with configuration.

    Args:
        model: The model name to use for the agent.

    Returns:
        Configured ClaudeAgentOptions instance.
    """
    return ClaudeAgentOptions(
        model=model,
        permission_mode=DEFAULT_PERMISSION_MODE,
        cwd=Path(__file__).parent,
        max_turns=DEFAULT_MAX_TURNS,
        max_budget_usd=DEFAULT_MAX_BUDGET_USD,
    )


def _create_empty_result(prompt: str) -> AgentResultSummary:
    """Create an empty result summary dictionary."""
    return AgentResultSummary(
        prompt=prompt,
        messages=[],
        total_cost_usd=0.0,
        num_turns=0,
        success=False,
    )


def _process_assistant_message(
    message: AssistantMessage,
    text_content: str,
    result_summary: AgentResultSummary,
    logger: logging.Logger,
    jsonl_logger: JSONLLogger,
) -> None:
    """Process and log an assistant message."""
    logger.info(f"Assistant: {text_content[:LOG_PREVIEW_LENGTH]}...")
    result_summary["messages"].append({
        "role": "assistant",
        "content": text_content,
        "model": message.model,
    })
    jsonl_logger.log_message(message, text_content)


def _process_result_message(
    message: ResultMessage,
    text_content: str,
    result_summary: AgentResultSummary,
    logger: logging.Logger,
    jsonl_logger: JSONLLogger,
) -> None:
    """Process and log a result message."""
    logger.info(f"Completed: {text_content}")
    result_summary["total_cost_usd"] = message.total_cost_usd or 0.0
    result_summary["num_turns"] = message.num_turns
    result_summary["success"] = not message.is_error
    result_summary["session_id"] = message.session_id
    jsonl_logger.log_message(message, text_content)


def _process_system_message(
    message: SystemMessage,
    text_content: str,
    logger: logging.Logger,
    jsonl_logger: JSONLLogger,
) -> None:
    """Process and log a system message."""
    logger.debug(f"System: {text_content}")
    jsonl_logger.log_message(message, text_content)


async def run_agent(
    prompt: str,
    model: str,
    logger: logging.Logger,
    jsonl_logger: JSONLLogger,
    session_manager: SessionManager,
) -> AgentResultSummary:
    """
    Run the Claude agent with the given prompt.

    Args:
        prompt: The prompt/command for the agent to execute.
        model: The model name to use for the agent.
        logger: Logger instance for text output.
        jsonl_logger: JSONL logger for structured output.
        session_manager: Session manager for handling session data.

    Returns:
        Dictionary containing the result summary.

    Raises:
        ValueError: If ANTHROPIC_API_KEY is not set.
        Exception: If agent execution fails.
    """
    load_dotenv()
    _validate_api_key()

    logger.info(f"Session ID: {session_manager.session_id}")
    logger.info(f"Session directory: {session_manager.config.session_dir}")
    logger.info(f"Model: {model}")
    logger.info(f"Starting agent with prompt: {prompt[:PROMPT_PREVIEW_LENGTH]}...")
    logger.debug(f"Working directory: {os.getcwd()}")

    options: ClaudeAgentOptions = _create_agent_options(model=model)
    result_summary: AgentResultSummary = _create_empty_result(prompt)

    try:
        async for message in query(prompt=prompt, options=options):
            text_content: str = extract_text_from_message(message)

            if isinstance(message, AssistantMessage):
                _process_assistant_message(
                    message, text_content, result_summary, logger, jsonl_logger
                )
            elif isinstance(message, ResultMessage):
                _process_result_message(
                    message, text_content, result_summary, logger, jsonl_logger
                )
            elif isinstance(message, SystemMessage):
                _process_system_message(message, text_content, logger, jsonl_logger)
            else:
                logger.debug(f"Message: {text_content}")

    except Exception as e:
        logger.error(f"Agent execution failed: {e}", exc_info=True)
        result_summary["error"] = str(e)
        raise

    # Copy Claude's native transcript if available
    if result_summary.get("session_id"):
        transcript_path: Path | None = session_manager.copy_claude_transcript(
            result_summary["session_id"]
        )
        if transcript_path:
            logger.info(f"Claude transcript copied to: {transcript_path}")

    return result_summary


# =============================================================================
# Summary Display
# =============================================================================

def _log_separator(logger: logging.Logger) -> None:
    """Log a separator line."""
    logger.info(SEPARATOR_CHAR * SEPARATOR_LENGTH)


def log_execution_summary(
    result: AgentResultSummary,
    logger: logging.Logger,
    jsonl_logger: JSONLLogger,
    session_manager: SessionManager,
) -> None:
    """
    Log the execution summary to the logger and JSONL file.

    Args:
        result: The agent execution result summary.
        logger: Logger instance for text output.
        jsonl_logger: JSONL logger for structured output.
        session_manager: Session manager instance.
    """
    _log_separator(logger)
    logger.info("EXECUTION SUMMARY")
    _log_separator(logger)

    logger.info(f"Session ID (local): {session_manager.session_id}")
    logger.info(f"Success: {result['success']}")
    logger.info(f"Total Cost: ${result['total_cost_usd']:.{COST_DECIMAL_PLACES}f}")
    logger.info(f"Turns: {result['num_turns']}")

    if result.get("session_id"):
        logger.info(f"Claude Session ID: {result['session_id']}")

    logger.info(f"Session directory: {session_manager.config.session_dir}")
    logger.info(f"Text log: {session_manager.config.log_file}")
    logger.info(f"JSONL log: {session_manager.config.jsonl_file}")

    _log_separator(logger)

    # Log summary to JSONL
    jsonl_logger.log_summary(result)


# =============================================================================
# Task Loading
# =============================================================================

def load_task(
    task_file: str | None = None,
    task_text: str | None = None,
) -> str:
    """
    Load the task from file or use provided text.

    Priority:
    1. If task_text is provided, use it directly
    2. If task_file is provided, read from that file
    3. Otherwise, read from the default task file (task.md)

    Args:
        task_file: Optional path to a task file.
        task_text: Optional inline task text.

    Returns:
        The task content as a string.

    Raises:
        FileNotFoundError: If the task file does not exist.
        ValueError: If the task file is empty.
    """
    # Priority 1: Use inline task text if provided
    if task_text:
        return task_text.strip()

    # Priority 2/3: Determine which file to read
    file_path: Path
    if task_file:
        file_path = Path(task_file)
    else:
        file_path = Path(__file__).parent / DEFAULT_TASK_FILE

    # Check if file exists
    if not file_path.exists():
        raise FileNotFoundError(
            ERROR_TASK_FILE_NOT_FOUND.format(task_file=file_path).strip()
        )

    # Read and validate content
    content: str = file_path.read_text(encoding=LOG_ENCODING).strip()
    if not content:
        raise ValueError(
            ERROR_TASK_FILE_EMPTY.format(task_file=file_path).strip()
        )

    return content


# =============================================================================
# Main Entry Point
# =============================================================================

async def main(
    session_id: str | None = None,
    model: str = DEFAULT_MODEL,
    task_file: str | None = None,
    task_text: str | None = None,
) -> None:
    """
    Main entry point for the agent script.

    Args:
        session_id: Optional session ID. If None, generates a unique one.
        model: The model name to use for the agent.
        task_file: Optional path to a task file.
        task_text: Optional inline task text.
    """
    # Load task before setting up logging (to fail fast on missing task)
    try:
        task: str = load_task(task_file=task_file, task_text=task_text)
    except (FileNotFoundError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    # Setup session and logging
    sessions_base_dir: Path = Path(__file__).parent / SESSIONS_DIR_NAME
    logs_base_dir: Path = Path(__file__).parent / LOGS_DIR_NAME

    session_manager: SessionManager = SessionManager(
        sessions_base_dir=sessions_base_dir,
        logs_base_dir=logs_base_dir,
        session_id=session_id,
    )

    logger: logging.Logger = setup_logging(session_manager.config.log_file)
    jsonl_logger: JSONLLogger = JSONLLogger(session_manager.config.jsonl_file)

    try:
        result: AgentResultSummary = await run_agent(
            task, model, logger, jsonl_logger, session_manager
        )
        log_execution_summary(result, logger, jsonl_logger, session_manager)

    except Exception as e:
        logger.error(f"Failed to run agent: {e}")
        sys.exit(1)

    finally:
        jsonl_logger.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run Claude Agent with logging",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Examples:
  # Run with default task file ({DEFAULT_TASK_FILE})
  python agent_rag.py

  # Run with a specific task file
  python agent_rag.py --task-file my_task.md

  # Run with inline task text
  python agent_rag.py --task "List all Python files in the project"

  # Combine options
  python agent_rag.py --model claude-opus-4-1-20250805 --task-file complex_task.md
""",
    )
    parser.add_argument(
        "--session-id",
        type=str,
        default=None,
        help="Optional session ID. If not provided, a unique one will be generated.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        help=f"Model to use for the agent (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--task-file",
        type=str,
        default=None,
        help=f"Path to a task file (default: {DEFAULT_TASK_FILE}).",
    )
    parser.add_argument(
        "--task",
        type=str,
        default=None,
        help="Inline task text. Overrides --task-file if both are provided.",
    )
    args = parser.parse_args()

    asyncio.run(
        main(
            session_id=args.session_id,
            model=args.model,
            task_file=args.task_file,
            task_text=args.task,
        )
    )
