from pathlib import Path

import pytest


def test_app_renderiza_sin_excepciones():
    streamlit_testing = pytest.importorskip(
        "streamlit.testing.v1",
        reason="Streamlit se instala junto con las dependencias del proyecto.",
    )
    app = Path(__file__).resolve().parents[1] / "app.py"

    resultado = streamlit_testing.AppTest.from_file(str(app)).run()

    assert not resultado.exception
    assert len(resultado.get("file_uploader")) == 1
