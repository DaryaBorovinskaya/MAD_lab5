import pandas as pd
import mplfinance as mpf
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import ta
from ta.volatility import DonchianChannel

# ---- 1. Загружаем CSV ----
df = pd.read_csv("SBER_250529_251129.csv", sep=';')

df['DATETIME'] = pd.to_datetime(
    df['<DATE>'] + ' ' + df['<TIME>'],
    format='%d/%m/%y %H:%M'
)

# ---- 3. Готовим данные ----
df.sort_values('DATETIME', inplace=True)


def is_swing_low(data, i, window=5):
    if i < window or i >= len(data) - window:
        return False
    # Проверяем, является ли этот минимум самым низким в окне
    return data['<LOW>'].iloc[i] == data['<LOW>'].iloc[i - window:i + window + 1].min()

def is_swing_high(data, i, window=5):
    if i < window or i >= len(data) - window:
        return False
    # Проверяем, является ли этот максимум самым высоким в окне
    return data['<HIGH>'].iloc[i] == data['<HIGH>'].iloc[i - window:i + window + 1].max()

# ---- 3. Находим свинговые точки ----
swing_lows = [i for i in range(len(df)) if is_swing_low(df, i, window=5)]
swing_highs = [i for i in range(len(df)) if is_swing_high(df, i, window=5)]

print(f"Найдено свинговых минимумов: {len(swing_lows)}")
print(f"Найдено свинговых максимумов: {len(swing_highs)}")

# ---- 4. Строим линии тренда через первые и последние свинги ----
trend_resistance = [np.nan] * len(df)
trend_support = [np.nan] * len(df)

# Преобразуем дату в числовое значение для регрессии
df['TIME_NUM'] = (df['DATETIME'] - df['DATETIME'].min()).dt.total_seconds()

# Линия сопротивления (через первый и последний свинг-максимум)
if len(swing_highs) >= 2:
    first_idx = swing_highs[0]
    last_idx = swing_highs[-1]
    x_points = [df['TIME_NUM'].iloc[first_idx], df['TIME_NUM'].iloc[last_idx]]
    y_points = [df['<HIGH>'].iloc[first_idx], df['<HIGH>'].iloc[last_idx]]
    coeffs_res = np.polyfit(x_points, y_points, 1)
    trend_resistance = np.polyval(coeffs_res, df['TIME_NUM'])

# Линия поддержки (через первый и последний свинг-минимум)
if len(swing_lows) >= 2:
    first_idx = swing_lows[0]
    last_idx = swing_lows[-1]
    x_points = [df['TIME_NUM'].iloc[first_idx], df['TIME_NUM'].iloc[last_idx]]
    y_points = [df['<LOW>'].iloc[first_idx], df['<LOW>'].iloc[last_idx]]
    coeffs_sup = np.polyfit(x_points, y_points, 1)
    trend_support = np.polyval(coeffs_sup, df['TIME_NUM'])





fig = go.Figure()
# ---- 4. Создаём интерактивный свечной график ----
fig.add_trace(go.Candlestick(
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
    hoverinfo="text",
    name="Свечи"
))


# Уровни поддержки и сопротивления
fig.add_trace(go.Scatter(
    x=df['DATETIME'],
    y=trend_resistance,
    mode='lines',
    line=dict(color='red', dash='dash', width=2),
    name='Линия сопротивления (тренда)'
))

fig.add_trace(go.Scatter(
    x=df['DATETIME'],
    y=trend_support,
    mode='lines',
    line=dict(color='green', dash='dash', width=2),
    name='Линия поддержки (тренда)'
))


# ---- 6. Настройки интерфейса для яркости и привлекательности ----
fig.update_layout(
    title={
        'text': "Акции СБЕР",
        'x': 0.5,
        'xanchor': 'center',
        'font': {'size': 24, 'color': '#2C3E50'}
    },
    xaxis_title="Дата",
    yaxis_title="Цена",
    xaxis_rangeslider_visible=False,
    template="plotly_white",
    hovermode="x unified",
    yaxis=dict(
        side="right",
        gridcolor='#EAECEE'  # светлый цвет сетки
    ),
    plot_bgcolor="white",  # фон графика — белый
    paper_bgcolor="white",  # фон всего окна — белый
    hoverlabel=dict(
        font_size=14,
        font_family="Arial",
        bgcolor="rgba(255, 255, 255, 0.95)",
        bordercolor="black",
        font_color="black",
    ),
    legend=dict(
        orientation="h",  # горизонтальное расположение легенды
        yanchor="bottom",
        y=1.02,
        xanchor="left",
        x=0.01,
        bgcolor="rgba(255, 255, 255, 0.8)"
    )
)

# ---- 7. Отображаем график ----
fig.show(config={
    "scrollZoom": True,
    "displaylogo": False,
    "modeBarButtonsToAdd": ["toggleSpikelines"],
    "responsive": True
})