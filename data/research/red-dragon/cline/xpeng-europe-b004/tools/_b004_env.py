import importlib.util as u

for m in ("pypdfium2", "fitz", "PIL", "pdf2image"):
    print(m, bool(u.find_spec(m)))
