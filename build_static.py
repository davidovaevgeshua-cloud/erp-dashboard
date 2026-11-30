"""Пересобирает docs/index.html со свежими данными MOEX (фолбэк — сохранённые CSV)."""
import json
import os
import sys
import datetime as dt

import plotly.io as pio

import core

BASE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(BASE, "docs")
os.makedirs(DOCS, exist_ok=True)

status = "данные из репозитория"
unchanged = False
if "--no-update" not in sys.argv:
    try:
        df, msg = core.update_from_moex(core.load_daily())
        status = msg
        unchanged = msg.startswith("Данные актуальны")
        # биржа не ответила — данные не менялись, страницу не трогаем
        if msg.startswith(("Ошибка загрузки", "MOEX не вернул")):
            print("WARN:", msg)
            status, unchanged = "данные из репозитория", True
    except Exception as exc:  # noqa: BLE001
        print("WARN:", exc)
        status, unchanged = "данные из репозитория", True
print("STATUS:", status)

# если данные не изменились — не трогаем HTML, чтобы не плодить пустые коммиты
if unchanged and "--force" not in sys.argv and \
        os.path.exists(os.path.join(DOCS, "index.html")):
    print("SKIP: пересборка не требуется")
    sys.exit(0)

figs = core.build_figures()
daily = figs["daily"]
last = daily.iloc[-1]
last_date = daily["date"].max()

MSK = dt.timezone(dt.timedelta(hours=3))
built_at = dt.datetime.now(dt.timezone.utc).astimezone(MSK)
SCHEDULE = "ежечасно 10:23–19:23 МСК и после закрытия сессии, по будням; GitHub может задерживать запуски"

CFG = {"displaylogo": False, "responsive": True,
       "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


def div(fig, first=False, div_id=None):
    return pio.to_html(fig, include_plotlyjs="cdn" if first else False,
                       full_html=False, config=CFG, div_id=div_id)


# конфигурация динамической медианы для дневных графиков
ts = [int(t.timestamp() * 1000) for t in daily["date"]]
median_cfg = json.dumps([
    {"id": "erp_daily", "suffix": "%", "t": ts,
     "v": [round(v * 100, 6) for v in daily["erp"]],
     "base": f'<span style="color:{core.COL_MEAN}">— — Историческое среднее '
             f'2014–2025: {core.hist_mean_erp():.2f}%</span>'},
    {"id": "pe_daily", "suffix": "", "t": ts,
     "v": [round(v, 6) for v in daily["pe"]],
     "base": f'<span style="color:{core.COL_MED}">···· Средний P/E '
             f'2016–2018: {core.PE_BENCH}</span>'},
    {"id": "dy_daily", "suffix": "%",
     "t": [int(t.timestamp() * 1000) for t in figs["dy"]["date"]],
     "v": [round(v * 100, 6) for v in figs["dy"]["dy"]],
     "base": core.dy_base_label(float((figs["dy"]["dy"] * 100).mean()))},
], ensure_ascii=False)

with open(os.path.join(BASE, "median_range.js"), encoding="utf-8") as f:
    median_js = (f.read().replace("__CFG__", median_cfg)
                 .replace("__DYN__", core.COL_DYN))
median_js = f"<script>\n{median_js}\n</script>"


_fc = core.current_eps_forecast()
eps_line = ("EPS<sub>12м</sub> — прогноз на 12 месяцев вперёд: взвешенное среднее прогнозов "
            "на текущий и следующий год по доле оставшихся дней года. Прогноз с "
            + dt.date.fromisoformat(_fc["from"]).strftime("%d.%m.%Y") + ": "
            + ", ".join(f"{y} — {v}" for y, v in _fc["values"].items())
            + f"; EPS<sub>12м</sub> на последнюю дату — {core.eps_for(last_date.date()):.0f}.")

_dps = core.current_dps_forecast()
dy_last = figs["dy"].iloc[-1]
dps_line = ("Дивидендная доходность NTM = DPS<sub>12м</sub> / IMOEX, где DPS<sub>12м</sub> — "
            "прогноз дивиденда на акцию индекса на 12 месяцев вперёд, взвешенный по доле "
            "оставшихся дней года, как и EPS<sub>12м</sub>. Прогноз DPS: "
            + ", ".join(f"{y} — {v}" for y, v in _dps["values"].items())
            + f"; DPS<sub>12м</sub> на последнюю дату — {dy_last['dps_fwd']:.0f}.")


cards = [
    ("ERP на последнюю дату", f"{last['erp']*100:.2f}%"),
    ("P/E индекса", f"{last['pe']:.2f}"),
    ("IMOEX", f"{last['imoex']:,.0f}".replace(",", " ")),
    ("ОФЗ 5Y", f"{last['ofz5y']:.2f}%"),
    ("Дивдоходность NTM", f"{dy_last['dy']*100:.2f}%"),
]
cards_html = "".join(
    f'<div class="card"><div class="card-label">{k}</div>'
    f'<div class="card-value">{v}</div></div>' for k, v in cards)

html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ERP и P/E индекса Мосбиржи</title>
<style>
  :root {{ --ink:#111827; --muted:#6b7280; --line:#e5e7eb; --bg:#f8fafc; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
         font-family:Inter,"Segoe UI",Arial,sans-serif; }}
  header {{ background:#0f172a; color:#fff; padding:32px 24px; }}
  .wrap {{ max-width:1180px; margin:0 auto; padding:0 24px; }}
  header h1 {{ margin:0 0 6px; font-size:26px; font-weight:600; }}
  header p {{ margin:0; color:#94a3b8; font-size:14px; }}
  header p.sched {{ margin-top:6px; font-size:13px; color:#a3b2c4; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr));
            gap:14px; margin:24px 0 8px; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:16px 18px; }}
  .card-label {{ font-size:12px; color:var(--muted); text-transform:uppercase;
                 letter-spacing:.04em; }}
  .card-value {{ font-size:26px; font-weight:600; margin-top:6px; }}
  section {{ background:#fff; border:1px solid var(--line); border-radius:14px;
             padding:20px 20px 28px; margin:22px 0; }}
  h2 {{ font-size:20px; margin:0 0 4px; }}
  .sub {{ color:var(--muted); font-size:13px; margin:0 0 16px; }}
  .note {{ color:var(--muted); font-size:12px; margin-top:10px; line-height:1.5; }}
  footer {{ color:var(--muted); font-size:12px; padding:24px; text-align:center; }}
</style>
</head>
<body>
<header><div class="wrap">
  <h1>ERP и P/E индекса Мосбиржи</h1>
  <p>Данные на {last_date:%d.%m.%Y} · страница пересобрана {built_at:%d.%m.%Y %H:%M} МСК</p>
  <p class="sched">Автообновление {SCHEDULE} · результат последнего запуска: {status}</p>
</div></header>
<div class="wrap">
  <div class="cards">{cards_html}</div>

  <section>
    <h2>Раздел 1. Форвардный ERP</h2>
    <p class="sub">ERP = EPS<sub>12м</sub> / IMOEX − доходность ОФЗ 5Y, где EPS<sub>12м</sub> — прогноз прибыли индекса на 12 месяцев вперёд. Таймфрейм сужается
       кнопками, ползунком под графиком или выделением мышью;
       медиана пересчитывается по выбранному диапазону.</p>
    {div(figs['erp_daily'], first=True, div_id='erp_daily')}
    {div(figs['erp_bar'])}
    <p class="note">Годы 2014–2024 — исторические значения из ERP.xlsx; 2025 — среднее дневных значений на EPS<sub>12м</sub>; кварталы 2026 рассчитаны как
       среднее дневных значений; «Сейчас» — ERP на последнюю доступную дату.
       Среднее и медиана на столбчатом графике считаются только по завершённым
       годам 2014–2025. На дневном графике тёмная штрихпунктирная линия — медиана
       по той части ряда, которая видна в выбранном диапазоне.</p>
  </section>

  <section>
    <h2>Раздел 2. P/E индекса</h2>
    <p class="sub">P/E = IMOEX / EPS<sub>12м</sub> — рассчитывается из тех же данных и
       обновляется вместе с ERP. {eps_line}</p>
    {div(figs['pe_daily'], div_id='pe_daily')}
    {div(figs['pe_bar'])}
    <p class="note">Зелёная пунктирная линия на дневном графике — средний P/E 2016–2018
       ({core.PE_BENCH}); тёмная штрихпунктирная — медиана выбранного диапазона.</p>
  </section>

  <section>
    <h2>Раздел 3. Дивидендная доходность NTM</h2>
    <p class="sub">{dps_line}</p>
    {div(figs['dy_daily'], div_id='dy_daily')}
    <p class="note">Ряд начинается с {figs["dy"]["date"].min():%d.%m.%Y} и строится по дневным закрытиям IMOEX.
       Истории ревизий прогноза DPS нет, поэтому текущий прогноз применяется ко всему ряду.
       Красная пунктирная линия — среднее с начала 2026 года; тёмная штрихпунктирная —
       медиана выбранного диапазона.</p>
  </section>

  <section>
    <h2>Раздел 4. Совмещённая динамика</h2>
    <p class="sub">Три синхронизированные панели с 2025 года: индекс, безрисковая ставка
       и премия за риск. Подсказка показывает все три значения на одну дату.</p>
    {div(figs['combined'])}
  </section>
</div>
<footer>Источник данных: MOEX ISS API (свечи IMOEX и кривая бескупонной доходности).
  Автообновление {SCHEDULE}; новые точки появляются только по торговым дням.
  Сборка {built_at:%d.%m.%Y %H:%M} МСК.</footer>
{median_js}
</body>
</html>
"""

out = os.path.join(DOCS, "index.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("written:", out, os.path.getsize(out) // 1024, "KB")
