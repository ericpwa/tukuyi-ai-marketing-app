"""Streamlit no-key integration tests; synthetic order data only."""
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import pytest
from openpyxl import Workbook
from streamlit.testing.v1 import AppTest


def field(app, suffix):
    return next(w for w in app.text_input if w.label.endswith(suffix))


def load_app(data, filename="DD.csv"):
    app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=15).run()
    assert not app.exception
    field(app, "(Revenue)").input("DD-KEEP")
    field(app, "(Quantity)").input("DD-BOX")
    field(app, "(Gross Margin)").input("37%")
    field(app, "(Net Margin)").input("11%").run()
    app.file_uploader[0].upload(filename, data).run()
    assert not app.exception
    return app


def test_excel_sync():
    with patch("socket.socket.connect", side_effect=AssertionError) as network:
        wb = Workbook()
        wb.active.append(["qty", "budget_per_box"])
        wb.active.append([8, 152])
        data = BytesIO()
        wb.save(data)
        app = load_app(data.getvalue(), "DD.xlsx")
        app.button(key="btn_sync_p1_data").click().run()
        assert not app.exception
        assert field(app, "(Revenue)").value == "NT$ 1,216"
        assert field(app, "(Quantity)").value == "8 盒"
        network.assert_not_called()


@pytest.mark.parametrize("action", ["btn_sync_p1_data", "btn_sync_back_p1"])
def test_both_sync_actions(action):
    with patch("socket.socket.connect", side_effect=AssertionError) as network:
        app = load_app(b"qty,budget_per_box\n2,130\n3,100\n")
        app.button(key=action).click().run()
        assert any("已同步" in m.value for m in app.success)
        app.run()
        assert not app.exception
        assert field(app, "(Revenue)").value == "NT$ 560"
        assert field(app, "(Quantity)").value == "5 盒"
        assert field(app, "(Gross Margin)").value == "37%"
        assert field(app, "(Net Margin)").value == "11%"
        network.assert_not_called()


@pytest.mark.parametrize("data", [
    b"qty,budget_per_box\n2,not-a-price\n", b"qty\n3\n",
    b"qty,budget_per_box\n1,\n", b"qty,budget_per_box\n",
    b"qty,budget_per_box\n1,inf\n", b"qty,budget_per_box\n-1,200\n",
    b"qty,budget_per_box\n2.5,100\n", b"\xff\xfe", b"qty,budget_per_box\n1,-10\n",
])
def test_invalid_upload_does_not_overwrite_manual_values(data):
    with patch("socket.socket.connect", side_effect=AssertionError) as network:
        app = load_app(data)
        app.button(key="btn_sync_back_p1").click().run()
        assert not app.exception
        assert any("未同步" in m.value for m in app.warning)
        assert not any("已同步" in m.value for m in app.success)
        assert field(app, "(Revenue)").value == "DD-KEEP"
        assert field(app, "(Quantity)").value == "DD-BOX"
        network.assert_not_called()
