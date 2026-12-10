import re
import unicodedata


def norm(s) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", s).strip()


def fmt_num(x, dec=0) -> str:
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x, dec=2) -> str:
    """x en decimal -> '1,25 %'"""
    return fmt_num(x * 100, dec) + " %"
