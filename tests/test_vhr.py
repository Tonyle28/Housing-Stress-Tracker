"""VHR (S12) parser tests on a real page capture (2026-12-19, tests/fixtures/s12_vhr_page.html).

The numbers are REAL published figures, not synthetic. Edited copies of the page (marked in each test)
check that the parser refuses a page whose shape or totals look wrong. No network.
"""

from pathlib import Path

import pandas as pd
import pytest

from extractors import vhr

FIXTURE = Path(__file__).parent / "fixtures" / "s12_vhr_page.html"
HTML = FIXTURE.read_text()
SEP26 = pd.Timestamp("2026-09-30")


@pytest.fixture(scope="module")
def df():
    with pytest.warns(UserWarning):  # the known slip, see test_small_source_slip_warns_but_large_gap_stops
        return vhr.parse_html(HTML)


def _value(df, group, subset, table, category, quarter=SEP26):
    row = df[(df.applicant_group == group) & (df.application_subset == subset)
             & (df.table_id == table) & (df.category == category) & (df.quarter == quarter)]
    assert len(row) == 1
    return row.iloc[0]


def test_all_20_tables_and_5_quarters(df):
    tables = df[["applicant_group", "application_subset", "table_id"]].drop_duplicates()
    assert len(tables) == 20
    assert sorted(df["quarter"].unique()) == list(pd.date_range("2025-09-30", periods=5, freq="QE"))
    assert len(df) == 103 * 5  # 103 table rows (incl. Total) x 5 quarters
    assert list(df.columns) == vhr.COLUMNS


def test_sep26_checkpoint(df):
    assert _value(df, "new", "all", "application_type", "Priority").value == 32_947
    assert _value(df, "new", "all", "application_type", "Register of interest").value == 24_657  # &nbsp; label
    assert _value(df, "new", "all", "application_type", "Total").value == 57_604
    assert _value(df, "transfer", "all", "application_type", "Total").value == 11_305


def test_suppressed_cells_are_null_not_zero(df):
    rows = df[(df.table_id == "vhr_category") & df.category.str.startswith("Emergency management")]
    assert len(rows) == 10 and rows["is_suppressed"].all() and rows["value"].isna().all()
    assert (df["is_suppressed"] == df["value"].isna()).all()


def test_source_typos_are_fixed(df):
    # '3.558' on the page; the Jun-26 total (10,950) only adds up with 3,558
    assert _value(df, "transfer", "all", "household_type", "Single parent", pd.Timestamp("2026-06-30")).value == 3_558
    # 'Singles general' in one table only
    priority = df[(df.application_subset == "priority_access") & (df.table_id == "household_type")]
    assert "Single general" in set(priority.category) and "Singles general" not in set(df.category)


def test_small_source_slip_warns_but_large_gap_stops():
    # REAL slip on the page: transfer bedrooms Jun-26 rows sum to 10,923 but Total says 10,950
    with pytest.warns(UserWarning, match="differ slightly"):
        vhr.parse_html(HTML)
    edited = HTML.replace("<td>16,500&nbsp;</td>", "<td>26,500&nbsp;</td>")  # EDITED copy
    with pytest.raises(ValueError, match="add up"):
        vhr.parse_html(edited)


def test_rejects_unknown_heading_and_missing_table():
    with pytest.raises(ValueError, match="heading"):
        vhr.parse_html(HTML.replace("Household type — transfer", "Household size — transfer"))  # EDITED
    start = HTML.index("<h3>Preferred social housing provider — transfer")
    end = HTML.index("</table>", start) + len("</table>")
    with pytest.raises(ValueError, match="missing tables"):
        vhr.parse_html(HTML[:start] + HTML[end:])  # EDITED: one table removed


def test_rejects_unexpected_cell():
    with pytest.raises(ValueError, match="cell value"):
        vhr.parse_html(HTML.replace("<td>936&nbsp;</td>", "<td>n/a</td>"))  # EDITED


def test_run_keeps_a_snapshot_only_when_numbers_change(tmp_path, monkeypatch):
    raw, out = tmp_path / "raw", tmp_path / "landing" / "s12_vhr.parquet"
    pages = iter([
        HTML,
        HTML.replace("<title>", "<title>Markup change only "),  # same numbers, different bytes
        # EDITED: a revised figure (and its totals), as the source does after quality checks
        HTML.replace("<td>3,795&nbsp;</td>", "<td>3,796&nbsp;</td>")
            .replace("<td>27,558&nbsp;</td>", "<td>27,557&nbsp;</td>"),
    ])
    monkeypatch.setattr(vhr, "fetch", lambda: next(pages).encode())

    first = vhr.run(raw_dir=raw, output=out)
    second = vhr.run(raw_dir=raw, output=out)
    third = vhr.run(raw_dir=raw, output=out)

    assert len(list(raw.glob("*.html"))) == 2
    assert first["snapshot_at"].nunique() == 1 and len(second) == len(first)
    assert third["snapshot_at"].nunique() == 2 and len(third) == 2 * len(first)
    sep25 = third[(third.table_id == "aboriginal") & (third.application_subset == "priority_access")
                  & (third.category == "Aboriginal households") & (third.quarter == "2025-09-30")]
    assert sorted(sep25["value"].tolist()) == [3_795, 3_796]
