from couchbase_mcp_server.sql_safety import first_statement_keyword, is_mutating_query


def test_first_statement_keyword_skips_comments() -> None:
    query = """
    -- show top hotels
    SELECT * FROM `hotel` LIMIT 5;
    """

    assert first_statement_keyword(query) == "select"


def test_read_queries_are_allowed() -> None:
    assert not is_mutating_query("SELECT `name` FROM `hotel` LIMIT 5;")


def test_mutating_queries_are_detected() -> None:
    assert is_mutating_query("UPDATE `hotel` SET `name` = 'x';")
    assert is_mutating_query("/* comment */ DELETE FROM `hotel` WHERE `id` = 'x';")

