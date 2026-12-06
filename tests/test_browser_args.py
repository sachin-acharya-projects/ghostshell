import pytest

from ghostshell.utils.browser_args import parse_browser_command


def test_parse_plain_command() -> None:
    opts = parse_browser_command("get-passwords")
    assert opts.base_command == "get-passwords"
    assert opts.browsers == []
    assert opts.output is None
    assert opts.additional_paths == []
    assert opts.to_client_command() == "get-passwords"


def test_parse_all_flags_and_aliases() -> None:
    opts = parse_browser_command(
        'get-passwords --browser chrome,edge -brws firefox -out "/tmp/my out.json" '
        '--additional-paths "/opt/My Browser" /var/tmp/extra'
    )
    assert opts.base_command == "get-passwords"
    assert opts.browsers == ["chrome", "edge", "firefox"]
    assert opts.output == "/tmp/my out.json"
    assert opts.additional_paths == ["/opt/My Browser", "/var/tmp/extra"]

    client_cmd = opts.to_client_command()
    assert "--output" not in client_cmd
    assert "-out" not in client_cmd
    assert "--browsers chrome,edge,firefox" in client_cmd
    assert "'/opt/My Browser'" in client_cmd


def test_parse_unknown_flag_raises() -> None:
    with pytest.raises(ValueError):
        parse_browser_command("get-passwords --unknown-flag foo")
