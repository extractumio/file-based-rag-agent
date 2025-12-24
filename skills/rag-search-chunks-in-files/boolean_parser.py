"""
Boolean Query Parser for RAG Search.

Parses complex boolean queries like:
    ("some phrase" AND "other phrase") OR "some third phrase"

Uses pyparsing for robust parsing of nested boolean expressions.

Usage:
    from boolean_parser import parse_boolean_query, extract_terms, evaluate_expression
    
    query = '("accessib* parking" AND "disab*") OR "handicap* space*"'
    expr = parse_boolean_query(query)
    terms = extract_terms(expr)
    matches = evaluate_expression(expr, chunk_text)
"""

# =============================================================================
# Imports
# =============================================================================

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Union

from pyparsing import (
    CaselessKeyword,
    ParseException,
    ParserElement,
    QuotedString,
    Word,
    alphanums,
    alphas,
    infix_notation,
    OpAssoc,
)


# =============================================================================
# Type Definitions
# =============================================================================

class BoolOp(Enum):
    """Boolean operators."""
    AND = "and"
    OR = "or"
    NOT = "not"


@dataclass
class Term:
    """A search term (quoted phrase or single word with optional wildcards)."""
    value: str
    
    def __repr__(self) -> str:
        return f'Term("{self.value}")'


@dataclass
class BoolExpr:
    """A boolean expression node in the AST."""
    op: BoolOp
    left: Union[BoolExpr, Term]
    right: Union[BoolExpr, Term, None] = None  # None for unary NOT
    
    def __repr__(self) -> str:
        if self.op == BoolOp.NOT:
            return f"NOT({self.left})"
        return f"({self.left} {self.op.value.upper()} {self.right})"


# Type alias for expression tree nodes
ExprNode = Union[BoolExpr, Term]


# =============================================================================
# Parser Implementation
# =============================================================================

# Enable packrat parsing for better performance
ParserElement.enable_packrat()


def _create_parser() -> ParserElement:
    """Create the pyparsing grammar for boolean queries.
    
    Grammar:
        expr     := term ((AND | OR) term)*
        term     := NOT? (PHRASE | WORD | '(' expr ')')
        PHRASE   := '"' ... '"' | "'" ... "'"
        WORD     := alphanumeric with wildcards
        AND      := 'and' | 'AND' | '&&'
        OR       := 'or' | 'OR' | '||'
        NOT      := 'not' | 'NOT' | '!'
    
    Returns:
        Configured pyparsing parser element.
    """
    # Keywords (case-insensitive)
    AND = CaselessKeyword("and") | CaselessKeyword("&&")
    OR = CaselessKeyword("or") | CaselessKeyword("||")
    NOT = CaselessKeyword("not") | CaselessKeyword("!")
    
    # Operands
    # Quoted phrases (double or single quotes)
    quoted_phrase = QuotedString('"', esc_char='\\') | QuotedString("'", esc_char='\\')
    
    # Unquoted words (alphanumeric + wildcards)
    word_chars = alphanums + "*_-."
    unquoted_word = Word(alphas + "*", word_chars)
    
    # A term is either a quoted phrase or an unquoted word
    operand = quoted_phrase | unquoted_word
    operand.set_parse_action(lambda tokens: Term(tokens[0]))
    
    # Build expression with operator precedence
    # NOT has highest precedence, then AND, then OR
    expr = infix_notation(
        operand,
        [
            (NOT, 1, OpAssoc.RIGHT, _process_not),
            (AND, 2, OpAssoc.LEFT, _process_binary),
            (OR, 2, OpAssoc.LEFT, _process_binary),
        ],
    )
    
    return expr


def _process_not(tokens: list) -> ExprNode:
    """Process NOT operator tokens into BoolExpr.
    
    Args:
        tokens: Parsed tokens [[NOT, operand]].
    
    Returns:
        BoolExpr with NOT operation.
    """
    items = tokens[0]
    # items = [NOT, operand]
    return BoolExpr(op=BoolOp.NOT, left=items[1])


def _process_binary(tokens: list) -> ExprNode:
    """Process binary operator (AND/OR) tokens into BoolExpr.
    
    Args:
        tokens: Parsed tokens [[left, op, right, op, right, ...]].
    
    Returns:
        BoolExpr tree for chained operations.
    """
    items = tokens[0]
    
    # Start with leftmost operand
    result = items[0]
    
    # Process pairs of (operator, operand)
    i = 1
    while i < len(items):
        op_str = items[i].lower()
        right = items[i + 1]
        
        if op_str in ("and", "&&"):
            op = BoolOp.AND
        else:  # or, ||
            op = BoolOp.OR
        
        result = BoolExpr(op=op, left=result, right=right)
        i += 2
    
    return result


# Global parser instance (created once)
_PARSER: ParserElement | None = None


def _get_parser() -> ParserElement:
    """Get or create the global parser instance.
    
    Returns:
        Configured pyparsing parser.
    """
    global _PARSER
    if _PARSER is None:
        _PARSER = _create_parser()
    return _PARSER


# =============================================================================
# Public API
# =============================================================================

def parse_boolean_query(query: str) -> ExprNode:
    """Parse a boolean query string into an expression tree.
    
    Args:
        query: Boolean query string.
            Examples:
            - '"some phrase"'
            - '"a" AND "b"'
            - '("a" AND "b") OR "c"'
            - 'NOT "excluded"'
            - '"accessib*" AND "parking"'
    
    Returns:
        Expression tree (Term or BoolExpr).
    
    Raises:
        ValueError: If query cannot be parsed.
    
    Examples:
        >>> expr = parse_boolean_query('"hello world"')
        >>> isinstance(expr, Term)
        True
        
        >>> expr = parse_boolean_query('"a" AND "b"')
        >>> expr.op == BoolOp.AND
        True
    """
    query = query.strip()
    if not query:
        raise ValueError("Empty query string")
    
    parser = _get_parser()
    
    try:
        result = parser.parse_string(query, parse_all=True)
        return result[0]
    except ParseException as e:
        raise ValueError(f"Failed to parse query: {e}") from e


def extract_terms(expr: ExprNode) -> set[str]:
    """Extract all unique search terms from an expression tree.
    
    Args:
        expr: Expression tree from parse_boolean_query().
    
    Returns:
        Set of all term values (without duplicates).
    
    Examples:
        >>> expr = parse_boolean_query('("a" AND "b") OR "c"')
        >>> sorted(extract_terms(expr))
        ['a', 'b', 'c']
    """
    if isinstance(expr, Term):
        return {expr.value}
    
    terms = extract_terms(expr.left)
    if expr.right is not None:
        terms |= extract_terms(expr.right)
    
    return terms


def evaluate_expression(
    expr: ExprNode,
    text: str,
    case_insensitive: bool = True,
    wildcard_to_regex: bool = True
) -> bool:
    """Evaluate if text satisfies the boolean expression.
    
    Args:
        expr: Expression tree from parse_boolean_query().
        text: Text content to check against.
        case_insensitive: Whether to ignore case in matching.
        wildcard_to_regex: Whether to convert * wildcards to .* regex.
    
    Returns:
        True if text satisfies the expression, False otherwise.
    
    Examples:
        >>> expr = parse_boolean_query('"hello" AND "world"')
        >>> evaluate_expression(expr, "Hello World!")
        True
        >>> evaluate_expression(expr, "Hello there!")
        False
    """
    if isinstance(expr, Term):
        pattern = expr.value
        
        # Convert wildcards if enabled
        if wildcard_to_regex and "*" in pattern and ".*" not in pattern:
            # Escape regex special chars except *
            pattern = re.escape(pattern).replace(r"\*", ".*")
        
        flags = re.IGNORECASE if case_insensitive else 0
        
        try:
            return bool(re.search(pattern, text, flags))
        except re.error:
            # If regex fails, try literal match
            if case_insensitive:
                return pattern.lower() in text.lower()
            return pattern in text
    
    # Handle boolean operators
    if expr.op == BoolOp.NOT:
        return not evaluate_expression(
            expr.left, text, case_insensitive, wildcard_to_regex
        )
    elif expr.op == BoolOp.AND:
        return (
            evaluate_expression(expr.left, text, case_insensitive, wildcard_to_regex)
            and evaluate_expression(expr.right, text, case_insensitive, wildcard_to_regex)
        )
    elif expr.op == BoolOp.OR:
        return (
            evaluate_expression(expr.left, text, case_insensitive, wildcard_to_regex)
            or evaluate_expression(expr.right, text, case_insensitive, wildcard_to_regex)
        )
    
    return False


def query_to_simple_patterns(query: str) -> list[str]:
    """Convert a boolean query to a list of simple patterns for ugrep.
    
    This extracts all terms for use as OR patterns in ugrep,
    then applies boolean filtering post-search.
    
    Args:
        query: Boolean query string.
    
    Returns:
        List of search patterns (terms with wildcards preserved).
    
    Examples:
        >>> patterns = query_to_simple_patterns('("a*" AND "b") OR "c"')
        >>> sorted(patterns)
        ['a*', 'b', 'c']
    """
    expr = parse_boolean_query(query)
    return list(extract_terms(expr))


# =============================================================================
# Main (for testing)
# =============================================================================

if __name__ == "__main__":
    # Test examples
    test_queries = [
        '"simple phrase"',
        '"a" AND "b"',
        '"a" OR "b"',
        'NOT "excluded"',
        '("a" AND "b") OR "c"',
        '"accessib*" AND "parking" AND "disab*"',
        '("fire safety" AND "egress") OR "emergency exit*"',
        'term1 AND term2 OR term3',
        '"phrase one" AND "phrase two" OR NOT "excluded"',
    ]
    
    for query in test_queries:
        print(f"\nQuery: {query}")
        try:
            expr = parse_boolean_query(query)
            print(f"  Parsed: {expr}")
            print(f"  Terms: {extract_terms(expr)}")
        except ValueError as e:
            print(f"  Error: {e}")
    
    # Test evaluation
    print("\n--- Evaluation Tests ---")
    expr = parse_boolean_query('"hello" AND "world"')
    print(f'"{expr}" against "Hello World!": {evaluate_expression(expr, "Hello World!")}')
    print(f'"{expr}" against "Hello there!": {evaluate_expression(expr, "Hello there!")}')
    
    expr = parse_boolean_query('"access*" AND "parking"')
    print(f'"{expr}" against "accessible parking spaces": {evaluate_expression(expr, "accessible parking spaces")}')

