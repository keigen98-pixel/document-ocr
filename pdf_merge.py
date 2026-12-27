"""Gabungkan beberapa PDF (atau gambar) menjadi satu PDF, sesuai urutan daftar."""
import os

import pymupdf

from pdf_common import (
    InvalidInputError, OperationCancelled, UserError, atomic_save,
    check_input_exists, check_not_same_file, open_as_pdf, output_path_for)


def default_output_path(first_input, output_dir=None):
    return output_path_for(first_input, "_gabungan", output_dir)


def merge_pdfs(input_paths, output_path, progress_cb=None, is_cancelled=None):
    """Gabung `input_paths` berurutan. progress_cb(file_selesai, total_file, info)."""
    if len(input_paths) < 2:
        raise InvalidInputError("Pilih minimal 2 file untuk digabung.")
    for path in input_paths:
        check_not_same_file(path, output_path)
        check_input_exists(path)

    out = pymupdf.open()
    try:
        for i, path in enumerate(input_paths, 1):
            if is_cancelled and is_cancelled():
                raise OperationCancelled()
            name = os.path.basename(path)
            try:
                src = open_as_pdf(path)
            except UserError as e:  # sebutkan file mana yang bermasalah
                raise InvalidInputError(f"{name}: {e}") from e
            try:
                out.insert_pdf(src)
            finally:
                src.close()
            if progress_cb:
                progress_cb(i, len(input_paths), f"{name} ditambahkan")
        pages = out.page_count
        atomic_save(out, output_path, garbage=3, deflate=True)
    finally:
        out.close()
    return {"files": len(input_paths), "pages": pages, "output": output_path}
