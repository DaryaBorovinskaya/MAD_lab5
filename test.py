import pandas as pd
import mplfinance as mpf
import pandas as pd
import plotly.graph_objects as go

# ---- 1. Загружаем CSV ----
df = pd.read_csv("SBER_250529_251129.csv", sep=';')

df['DATETIME'] = pd.to_datetime(
    df['<DATE>'] + ' ' + df['<TIME>'],
    format='%d/%m/%y %H:%M'
)

# ---- 3. Готовим данные ----
df.sort_values('DATETIME', inplace=True)

# ---- 4. Создаём интерактивный свечной график ----
fig = go.Figure(data=[
    go.Candlestick(
        x=df['DATETIME'],
        open=df['<OPEN>'],
        high=df['<HIGH>'],
        low=df['<LOW>'],
        close=df['<CLOSE>'],
        increasing_line_color='green',
        decreasing_line_color='red',
        hovertext=[
            f"TICKER: {t}<br>"
            f"DATE: {d}<br>"
            f"TIME: {tm}<br>"
            f"OPEN: {o}<br>"
            f"HIGH: {h}<br>"
            f"LOW: {l}<br>"
            f"CLOSE: {c}<br>"
            f"VOLUME: {v}"
            for t, d, tm, o, h, l, c, v in zip(
                df['<TICKER>'], df['<DATE>'], df['<TIME>'],
                df['<OPEN>'], df['<HIGH>'], df['<LOW>'],
                df['<CLOSE>'], df['<VOL>']
            )
        ],
        hoverinfo="text"
    )
])

# ---- 5. Настройки интерфейса ----
fig.update_layout(
    title="Акции СБЕР",
    xaxis_title="Дата",
    yaxis_title="Цена",
    xaxis_rangeslider_visible=False,
    template="plotly_white",            # стиль
    hovermode="x unified",             # единая подсказка по свечам
    yaxis=dict(side="right"),
    hoverlabel=dict(
        font_size=16,      # больше шрифт
        font_family="Arial",
        bgcolor="rgba(255, 255, 255, 0.95)",   # почти белый фон
        bordercolor="black",
        font_color="black",
    )

)

# кнопка "на весь экран"
fig.show(config={
    "scrollZoom": True,               # колесико мыши — зум
    "displaylogo": False,
    "modeBarButtonsToAdd": ["toggleSpikelines"],
    "responsive": True
})


