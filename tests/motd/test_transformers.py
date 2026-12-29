# ruff: file-ignore[boolean-positional-value-in-call]
from __future__ import annotations

import typing
from collections.abc import Callable

import pytest

from mcstatus.motd import Motd
from mcstatus.motd._transformers import _NothingTransformer
from mcstatus.responses._raw import RawJavaResponseMotd

if typing.TYPE_CHECKING:
    from mcstatus.motd.components import ParsedMotdComponent

MotdParseFunc: typing.TypeAlias = Callable[[RawJavaResponseMotd], str]
MotdParseFuncBedrockFlag: typing.TypeAlias = Callable[[RawJavaResponseMotd, bool], str]


def test_nothing_transformer():
    assert _NothingTransformer(bedrock=False).transform(Motd.parse("&1a&bfo&zo&r").parsed) == ""


class TestMotdPlain:
    @pytest.fixture(scope="class")
    @staticmethod
    def result() -> MotdParseFunc:
        return lambda text: Motd.parse(text).to_plain()

    def test_plain_text(self, result: MotdParseFunc):
        assert result("plain") == "plain"

    def test_removes_colors(self, result: MotdParseFunc):
        assert result("&1&ltext") == "text"

    def test_skip_web_colors(self, result: MotdParseFunc):
        assert result({"extra": [{"color": "#4000ff", "text": "colored text"}], "text": ""}) == "colored text"

    def test_skip_minecraft_colors(self, result: MotdParseFunc):
        assert result({"extra": [{"color": "red", "text": "colored text"}], "text": ""}) == "colored text"


class TestMotdMinecraft:
    @pytest.fixture(scope="class")
    @staticmethod
    def result() -> MotdParseFunc:
        return lambda text: Motd.parse(text).to_minecraft()

    @pytest.mark.parametrize("motd", ["&1&2&3&z", "§123§5bc&z", "§1§2§3§z"])
    @staticmethod
    def test_return_the_same(motd: str, result: MotdParseFunc):
        assert result(motd) == motd.replace("&", "§")

    def test_skip_web_colors(self, result: MotdParseFunc):
        assert result({"extra": [{"color": "#4000ff", "text": "colored text"}], "text": ""}) == "§rcolored text§r"


class TestMotdHTML:
    @pytest.fixture(scope="class")
    @staticmethod
    def result() -> MotdParseFuncBedrockFlag:
        return lambda text, bedrock: Motd.parse(text, bedrock=bedrock).to_html()

    def test_correct_output_java(self, result: MotdParseFuncBedrockFlag, source_java: RawJavaResponseMotd):
        assert result(source_java, False) == (
            "<p>top"
            "1<span style='color:rgb(179, 238, 255)'>2</span>"
            "<span style='color:rgb(0, 0, 0);text-shadow:0 0 1px rgb(0, 0, 0)'><span class=obfuscated>3</span>"
            "</span>"
            "<span style='color:rgb(0, 0, 170);text-shadow:0 0 1px rgb(0, 0, 42)'><b><s>4</span></b></s>"
            "<span style='color:rgb(0, 170, 0);text-shadow:0 0 1px rgb(0, 42, 0)'><i>5</span></i>"
            "<span style='color:rgb(0, 170, 170);text-shadow:0 0 1px rgb(0, 42, 42)'><u>6</span></u>"
            "<span style='color:rgb(0, 170, 170);text-shadow:0 0 1px rgb(0, 42, 42)'>7</span>"
            "<span style='color:rgb(170, 0, 0);text-shadow:0 0 1px rgb(42, 0, 0)'>8</span>"
            "<span style='color:rgb(170, 0, 170);text-shadow:0 0 1px rgb(42, 0, 42)'>9</span>"
            "<span style='color:rgb(255, 170, 0);text-shadow:0 0 1px rgb(64, 42, 0)'>10</span>"
            "<span style='color:rgb(170, 170, 170);text-shadow:0 0 1px rgb(42, 42, 42)'>11</span>"
            "<span style='color:rgb(85, 85, 85);text-shadow:0 0 1px rgb(21, 21, 21)'>12</span>"
            "<span style='color:rgb(85, 85, 255);text-shadow:0 0 1px rgb(21, 21, 63)'>13</span>"
            "<span style='color:rgb(85, 255, 85);text-shadow:0 0 1px rgb(21, 63, 21)'>14</span>"
            "<span style='color:rgb(85, 255, 255);text-shadow:0 0 1px rgb(21, 63, 63)'>15</span>"
            "<span style='color:rgb(255, 85, 85);text-shadow:0 0 1px rgb(63, 21, 21)'>16</span>"
            "<span style='color:rgb(255, 85, 255);text-shadow:0 0 1px rgb(63, 21, 63)'>17</span>"
            "<span style='color:rgb(255, 255, 85);text-shadow:0 0 1px rgb(63, 63, 21)'>18</span>"
            "<span style='color:rgb(255, 255, 255);text-shadow:0 0 1px rgb(63, 63, 63)'>19</span>"
            "20</p>"
        )

    def test_correct_output_bedrock(self, result: MotdParseFuncBedrockFlag, source_bedrock: RawJavaResponseMotd):
        assert result(source_bedrock, True) == (
            "<p>"
            "1"
            "<span style='color:rgb(0, 0, 0);text-shadow:0 0 1px rgb(0, 0, 0)'><span class=obfuscated>2</span></span>"
            "<span style='color:rgb(0, 0, 170);text-shadow:0 0 1px rgb(0, 0, 42)'><b>3</span></b>"
            "<span style='color:rgb(0, 170, 0);text-shadow:0 0 1px rgb(0, 42, 0)'><i>4</span></i>"
            "<span style='color:rgb(0, 170, 170);text-shadow:0 0 1px rgb(0, 42, 42)'>5</span>"
            "<span style='color:rgb(170, 0, 0);text-shadow:0 0 1px rgb(42, 0, 0)'>6</span>"
            "<span style='color:rgb(170, 0, 170);text-shadow:0 0 1px rgb(42, 0, 42)'>7</span>"
            "<span style='color:rgb(255, 170, 0);text-shadow:0 0 1px rgb(64, 42, 0)'>8</span>"
            "<span style='color:rgb(198, 198, 198);text-shadow:0 0 1px rgb(49, 49, 49)'>9</span>"
            "<span style='color:rgb(85, 85, 85);text-shadow:0 0 1px rgb(21, 21, 21)'>10</span>"
            "<span style='color:rgb(85, 85, 255);text-shadow:0 0 1px rgb(21, 21, 63)'>11</span>"
            "<span style='color:rgb(85, 255, 85);text-shadow:0 0 1px rgb(21, 63, 21)'>12</span>"
            "<span style='color:rgb(85, 255, 255);text-shadow:0 0 1px rgb(21, 63, 63)'>13</span>"
            "<span style='color:rgb(255, 85, 85);text-shadow:0 0 1px rgb(63, 21, 21)'>14</span>"
            "<span style='color:rgb(255, 85, 255);text-shadow:0 0 1px rgb(63, 21, 63)'>15</span>"
            "<span style='color:rgb(255, 255, 85);text-shadow:0 0 1px rgb(63, 63, 21)'>16</span>"
            "<span style='color:rgb(255, 255, 255);text-shadow:0 0 1px rgb(63, 63, 63)'>17</span>"
            "<span style='color:rgb(221, 214, 5);text-shadow:0 0 1px rgb(55, 53, 1)'>18</span>"
            "<span style='color:rgb(227, 212, 209);text-shadow:0 0 1px rgb(56, 53, 52)'>19</span>"
            "<span style='color:rgb(206, 202, 202);text-shadow:0 0 1px rgb(51, 50, 50)'>20</span>"
            "<span style='color:rgb(68, 58, 59);text-shadow:0 0 1px rgb(17, 14, 14)'>21</span>"
            "<span style='color:rgb(151, 22, 7);text-shadow:0 0 1px rgb(37, 5, 1)'>22</span>"
            "<span style='color:rgb(180, 104, 77);text-shadow:0 0 1px rgb(45, 26, 19)'>23</span>"
            "<span style='color:rgb(222, 177, 45);text-shadow:0 0 1px rgb(55, 44, 11)'>24</span>"
            "<span style='color:rgb(17, 159, 54);text-shadow:0 0 1px rgb(4, 40, 13)'>25</span>"
            "<span style='color:rgb(44, 186, 168);text-shadow:0 0 1px rgb(11, 46, 42)'>26</span>"
            "<span style='color:rgb(33, 73, 123);text-shadow:0 0 1px rgb(8, 18, 30)'>27</span>"
            "<span style='color:rgb(154, 92, 198);text-shadow:0 0 1px rgb(38, 23, 49)'>28</span>"
            "<span style='color:rgb(235, 114, 20);text-shadow:0 0 1px rgb(59, 29, 5)'>2930</span>"
            "31"
            "</p>"
        )

    def test_new_line_is_br_tag(self):
        motd = Motd.parse("Some cool\ntext")
        assert motd.to_html() == "<p>Some cool<br>text</p>"

    @pytest.mark.parametrize("bedrock", [False, True])
    @pytest.mark.parametrize(
        ("parsed_motd", "expected_html"),
        [
            (['<script title="\'">'], "<p>&lt;script title=&quot;&#x27;&quot;&gt;</p>"),
            (['<script title="<script>">'], "<p>&lt;script title=&quot;&lt;script&gt;&quot;&gt;</p>"),
            (["&lt;script&gt;\n"], "<p>&amp;lt;script&amp;gt;<br></p>"),
        ],
    )
    def test_escapes_untrusted_text(self, bedrock: bool, parsed_motd: list[ParsedMotdComponent], expected_html: str):
        motd = Motd(parsed_motd, raw="", bedrock=bedrock)
        assert motd.to_html() == expected_html

    @pytest.mark.parametrize("bedrock", [False, True])
    @pytest.mark.parametrize(
        ("raw_motd", "expected_html"),
        [
            ("§l<img>\n", "<p><b>&lt;img&gt;<br></b></p>"),
            ("before §l<script>§r after", "<p>before <b>&lt;script&gt;</b> after</p>"),
        ],
    )
    def test_escapes_parsed_text_with_formatting(self, bedrock: bool, raw_motd: str, expected_html: str):
        assert Motd.parse(raw_motd, bedrock=bedrock).to_html() == expected_html


class TestMotdAnsi:
    @pytest.mark.parametrize("bedrock", [False, True])
    @pytest.mark.parametrize(
        ("parsed_motd", "expected_ansi"),
        [
            (["safe", "".join(chr(code) for code in range(0x20) if code not in {9, 10}), "end"], "\033[0msafeend\033[0m"),
            (["safe", "".join(chr(code) for code in range(0x7F, 0xA0)), "end"], "\033[0msafeend\033[0m"),
            (["\n\t\U0001f469\u200d\U0001f4bb\u00a0end"], "\033[0m\n\t\U0001f469\u200d\U0001f4bb\u00a0end\033[0m"),
            (["\x1b", "[31m"], "\033[0m[31m\033[0m"),
            (["\033[0mtest\033[0m"], "\033[0m[0mtest[0m\033[0m"),
        ],
    )
    def test_strips_terminal_controls_from_text(
        self,
        bedrock: bool,
        parsed_motd: list[ParsedMotdComponent],
        expected_ansi: str,
    ):
        motd = Motd(parsed_motd, raw="", bedrock=bedrock)
        assert motd.to_ansi() == expected_ansi

    @pytest.mark.parametrize("bedrock", [False, True])
    @pytest.mark.parametrize(
        ("raw_motd", "expected_ansi"),
        [
            ("§lhello\x1b[31m", "\033[0m\033[1mhello[31m\033[0m"),
            ("§lhello\x9b31m§rworld", "\033[0m\033[1mhello31m\033[0mworld\033[0m"),
        ],
    )
    def test_preserves_generated_formatting(self, bedrock: bool, raw_motd: str, expected_ansi: str):
        assert Motd.parse(raw_motd, bedrock=bedrock).to_ansi() == expected_ansi

    @pytest.fixture(scope="class")
    @staticmethod
    def result() -> MotdParseFuncBedrockFlag:
        return lambda text, bedrock: Motd.parse(text, bedrock=bedrock).to_ansi()

    def test_correct_output_java(self, result: MotdParseFuncBedrockFlag, source_java: RawJavaResponseMotd):
        assert result(source_java, False) == (
            "\033[0mtop\033[0m"
            "1\033[0m"
            "\033[38;2;179;238;255m2\033[0m\033[0m"
            "\033[38;2;0;0;0m\033[5m3\033[0m\033[0m"
            "\033[38;2;0;0;170m\033[1m\033[9m4\033[0m\033[0m"
            "\033[38;2;0;170;0m\033[3m5\033[0m\033[0m"
            "\033[38;2;0;170;170m\033[4m6\033[0m\033[0m"
            "\033[38;2;0;170;170m7\033[0m\033[0m"
            "\033[38;2;170;0;0m8\033[0m\033[0m"
            "\033[38;2;170;0;170m9\033[0m\033[0m"
            "\033[38;2;255;170;0m10\033[0m\033[0m"
            "\033[38;2;170;170;170m11\033[0m\033[0m"
            "\033[38;2;85;85;85m12\033[0m\033[0m"
            "\033[38;2;85;85;255m13\033[0m\033[0m"
            "\033[38;2;85;255;85m14\033[0m\033[0m"
            "\033[38;2;85;255;255m15\033[0m\033[0m"
            "\033[38;2;255;85;85m16\033[0m\033[0m"
            "\033[38;2;255;85;255m17\033[0m\033[0m"
            "\033[38;2;255;255;85m18\033[0m\033[0m"
            "\033[38;2;255;255;255m19\033[0m\033[0m"
            "20\033[0m"
            "\033[0m\033[0m"
        )

    def test_correct_output_bedrock(self, result: MotdParseFuncBedrockFlag, source_bedrock: RawJavaResponseMotd):
        assert result(source_bedrock, True) == (
            "\033[0m"
            "1\033[0m"
            "\033[38;2;0;0;0m\033[5m2"
            "\033[0m\033[38;2;0;0;170m\033[1m3"
            "\033[0m\033[38;2;0;170;0m\033[3m4"
            "\033[0m\033[38;2;0;170;170m5"
            "\033[0m\033[38;2;170;0;0m6"
            "\033[0m\033[38;2;170;0;170m7"
            "\033[0m\033[38;2;255;170;0m8"
            "\033[0m\033[38;2;198;198;198m9"
            "\033[0m\033[38;2;85;85;85m10"
            "\033[0m\033[38;2;85;85;255m11"
            "\033[0m\033[38;2;85;255;85m12"
            "\033[0m\033[38;2;85;255;255m13"
            "\033[0m\033[38;2;255;85;85m14"
            "\033[0m\033[38;2;255;85;255m15"
            "\033[0m\033[38;2;255;255;85m16"
            "\033[0m\033[38;2;255;255;255m17"
            "\033[0m\033[38;2;221;214;5m18"
            "\033[0m\033[38;2;227;212;209m19"
            "\033[0m\033[38;2;206;202;202m20"
            "\033[0m\033[38;2;68;58;59m21"
            "\033[0m\033[38;2;151;22;7m22"
            "\033[0m\033[38;2;180;104;77m23"
            "\033[0m\033[38;2;222;177;45m24"
            "\033[0m\033[38;2;17;159;54m25"
            "\033[0m\033[38;2;44;186;168m26"
            "\033[0m\033[38;2;33;73;123m27"
            "\033[0m\033[38;2;154;92;198m28"
            "\033[0m\033[38;2;235;114;20m29"
            "30\033[0m31\033[0m"
        )
