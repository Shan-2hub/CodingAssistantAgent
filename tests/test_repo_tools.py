import pathlib
import pytest
import repo_tools
from reviewer import review_patch


def test_safe_rejects_parent_traversal(tmp_path):
    repo_tools.set_workspace(tmp_path)
    with pytest.raises(PermissionError):
        repo_tools._safe("../secret.txt")


def test_safe_rejects_absolute_path(tmp_path):
    repo_tools.set_workspace(tmp_path)
    with pytest.raises(PermissionError):
        repo_tools._safe(str(tmp_path / "secret.txt"))


def test_safe_rejects_symlink(tmp_path):
    repo_tools.set_workspace(tmp_path)
    outside = tmp_path.parent / "topic9_outside.txt"
    outside.write_text("do not read")
    link = tmp_path / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlink creation unavailable on this platform")
    with pytest.raises(PermissionError):
        repo_tools._safe("link.txt")


def test_apply_patch_rejects_test_file_changes(tmp_path):
    repo_tools.set_workspace(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_demo.py").write_text("def test_ok():\n    assert True\n")
    diff = "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n@@ -1,2 +1,2 @@\n def test_ok():\n-    assert True\n+    assert False\n"
    assert "test files are immutable" in repo_tools.apply_patch(diff)


def test_reviewer_rejects_test_edit_and_dangerous_diff():
    test_diff = "--- a/tests/test_x.py\n+++ b/tests/test_x.py\n@@ -1 +1 @@\n-x\n+y\n"
    assert not review_patch(test_diff)["approved"]
    dangerous = "--- a/src/app.py\n+++ b/src/app.py\n@@ -1 +1 @@\n-x\n+import subprocess\n"
    assert not review_patch(dangerous)["approved"]


def test_reviewer_approves_small_implementation_diff():
    diff = "--- a/src/app.py\n+++ b/src/app.py\n@@ -1 +1 @@\n-return 1\n+return 2\n"
    assert review_patch(diff)["approved"]
