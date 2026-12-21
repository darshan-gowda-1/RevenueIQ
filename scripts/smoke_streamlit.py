from streamlit.testing.v1 import AppTest

t = AppTest.from_file("streamlit_app.py", default_timeout=90).run()
for x in t.sidebar.radio[0].options:
    t.sidebar.radio[0].set_value(x).run()
    assert not t.exception, t.exception
    print(x, "PASS")
