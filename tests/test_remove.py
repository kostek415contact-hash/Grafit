import os

from grafit.system import remove


def _file(path, size=10):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def test_projector_goes_with_the_last_model(tmp_path):
    root = tmp_path / "models"
    a = _file(root / "me" / "Tiny-GGUF" / "Tiny-Q4.gguf")
    b = _file(root / "me" / "Tiny-GGUF" / "Tiny-Q8.gguf")
    proj = _file(root / "me" / "Tiny-GGUF" / "mmproj-F16.gguf")
    _file(root / "me" / "Tiny-GGUF" / ".grafit-repo")
    remove.delete_gguf(str(a), [root])
    assert not a.exists() and b.exists() and proj.exists()


def test_split_model_in_cache_frees_the_blobs(tmp_path):
    root = tmp_path / "hub"
    links = []
    for n in (1, 2):
        blob = _file(root / "models--a--b" / "blobs" / ("h%d" % n))
        link = root / "models--a--b" / "snapshots" / "1" / ("M-0000%d-of-00002.gguf" % n)
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(blob, link)
        links += [link, blob]
    remove.delete_gguf(str(links[0]), [root])
    assert not any(f.exists() or f.is_symlink() for f in links)


def test_a_link_out_of_the_model_folders_keeps_the_target(tmp_path):
    root = tmp_path / "models"
    target = _file(tmp_path / "elsewhere" / "M.gguf")
    link = root / "M.gguf"
    root.mkdir()
    os.symlink(target, link)
    remove.delete_gguf(str(link), [root])
    assert target.exists() and not link.is_symlink() and root.is_dir()
