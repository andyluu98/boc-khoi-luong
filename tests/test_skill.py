import re

from boc_khoi_luong import cai_skill

DDC = "github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction"


def test_skill_co_frontmatter_va_ghi_nguon():
    skills = cai_skill.danh_sach_skill()
    names = {s.name for s in skills}
    assert "boc-khoi-luong" in names and len(names) >= 6
    so_ddc = 0
    for s in skills:
        text = (s / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"---\nname: ([a-z0-9-]+)\ndescription: (.+?)\n---\n", text, re.S)
        assert m and m.group(1) == s.name, s.name
        assert chr(0x2014) not in text and chr(0x2013) not in text, s.name  # không dùng gạch dài
        if DDC in text:
            so_ddc += 1
            assert "MIT" in text and "NOTICE.md" in text
    assert 5 <= so_ddc <= 8


def test_cai_skill_khong_xoa_ban_cu(tmp_path, monkeypatch):
    monkeypatch.setattr(cai_skill, "backup_root", lambda: tmp_path / "_backup")
    dich = tmp_path / "skills"
    assert cai_skill.main(["--dich", str(dich), "--chi", "boc-khoi-luong"]) == 0
    f = dich / "boc-khoi-luong" / "SKILL.md"
    assert f.is_file()
    f.write_text("ban sua tay", encoding="utf-8")
    assert cai_skill.main(["--dich", str(dich), "--chi", "boc-khoi-luong"]) == 0
    cu = list((tmp_path / "_backup").glob("boc-khoi-luong_*"))
    assert len(cu) == 1 and (cu[0] / "SKILL.md").read_text(encoding="utf-8") == "ban sua tay"
    assert cai_skill.main(["--chi", "khong-co"]) == 1
