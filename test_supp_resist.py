import pandas as pd
import plotly.graph_objects as go
import numpy as np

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
    return data['<LOW>'].iloc[i] == data['<LOW>'].iloc[i - window:i + window + 1].min()

def is_swing_high(data, i, window=5):
    if i < window or i >= len(data) - window:
        return False
    return data['<HIGH>'].iloc[i] == data['<HIGH>'].iloc[i - window:i + window + 1].max()

# ---- 3. Находим свинговые точки ----
swing_lows = [i for i in range(len(df)) if is_swing_low(df, i, window=5)]
swing_highs = [i for i in range(len(df)) if is_swing_high(df, i, window=5)]

print(f"Найдено свинговых минимумов: {len(swing_lows)}")
print(f"Найдено свинговых максимумов: {len(swing_highs)}")

# ---- 4. Параметры для скользящего окна по свингам ----
swing_window_size = 8  # количество свингов в сегменте (минимум 2)
swing_overlap = 1      # перекрытие (на сколько свингов сдвигаем окно)

# Преобразуем дату в число дней с начала
df['TIME_DAY'] = (df['DATETIME'] - df['DATETIME'].min()).dt.days

# ---- 5. Функция для построения параллельных линий поддержки и сопротивления ----
def create_parallel_trend_lines(swing_low_indices, swing_high_indices, data, time_col, low_col, high_col):
    if len(swing_low_indices) < 2 or len(swing_high_indices) < 2:
        return [np.nan] * len(data), [np.nan] * len(data)

    # Берём первую и последнюю точку из каждого списка
    x_low = [data[time_col].iloc[swing_low_indices[0]], data[time_col].iloc[swing_low_indices[-1]]]
    y_low = [data[low_col].iloc[swing_low_indices[0]], data[low_col].iloc[swing_low_indices[-1]]]

    x_high = [data[time_col].iloc[swing_high_indices[0]], data[time_col].iloc[swing_high_indices[-1]]]
    y_high = [data[high_col].iloc[swing_high_indices[0]], data[high_col].iloc[swing_high_indices[-1]]]

    # Вычисляем средний наклон (берём среднее между наклонами поддержки и сопротивления)
    slope_low = (y_low[1] - y_low[0]) / (x_low[1] - x_low[0])
    slope_high = (y_high[1] - y_high[0]) / (x_high[1] - x_high[0])
    avg_slope = (slope_low + slope_high) / 2

    # Определяем начальную точку для средней линии (например, по среднему значению в первой точке)
    x_start = (x_low[0] + x_high[0]) / 2
    y_start = (y_low[0] + y_high[0]) / 2

    # Уравнение средней линии: y = avg_slope * (x - x_start) + y_start
    trend_line = avg_slope * (data[time_col] - x_start) + y_start

    # Смещаем вверх и вниз для поддержки и сопротивления
    # Вычисляем смещения как разницу между реальной точкой и средней линией
    offset_support = y_low[0] - (avg_slope * (x_low[0] - x_start) + y_start)
    offset_resistance = y_high[0] - (avg_slope * (x_high[0] - x_start) + y_start)

    support_line = trend_line + offset_support
    resistance_line = trend_line + offset_resistance

    return support_line, resistance_line

# ---- 6. Создаём сегменты и строим параллельные линии ----
trend_lines_support = []
trend_lines_resistance = []

# Используем скользящее окно по индексам свингов
for i in range(0, len(swing_lows) - swing_window_size + 1, swing_window_size - swing_overlap):
    swing_segment_low = swing_lows[i:i + swing_window_size]
    # Найдём соответствующие свинги-максимумы, которые близки по времени
    start_time = df['TIME_DAY'].iloc[swing_segment_low[0]]
    end_time = df['TIME_DAY'].iloc[swing_segment_low[-1]]

    # Фильтруем свинги-максимумы в том же временном диапазоне
    swing_segment_high = [idx for idx in swing_highs if start_time <= df['TIME_DAY'].iloc[idx] <= end_time]

    if len(swing_segment_high) >= 2:
        sup_line, res_line = create_parallel_trend_lines(
            swing_segment_low, swing_segment_high, df, 'TIME_DAY', '<LOW>', '<HIGH>'
        )
        trend_lines_support.append(sup_line)
        trend_lines_resistance.append(res_line)

print(f"Создано парных линий поддержки: {len(trend_lines_support)}")
print(f"Создано парных линий сопротивления: {len(trend_lines_resistance)}")

# ---- 7. Создаём интерактивный свечной график ----
fig = go.Figure()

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

# Добавляем параллельные линии поддержки и сопротивления
for idx, (sup_line, res_line) in enumerate(zip(trend_lines_support, trend_lines_resistance)):
    # Линия поддержки (зелёная)
    fig.add_trace(go.Scatter(
        x=df['DATETIME'],
        y=sup_line,
        mode='lines',
        line=dict(color='green', dash='dot', width=1),
        name=f'Поддержка {idx+1}',
        showlegend=False
    ))
    # Линия сопротивления (красная)
    fig.add_trace(go.Scatter(
        x=df['DATETIME'],
        y=res_line,
        mode='lines',
        line=dict(color='red', dash='dot', width=1),
        name=f'Сопротивление {idx+1}',
        showlegend=False
    ))

# ---- 8. Настройки интерфейса ----
fig.update_layout(
    title={
        'text': "Акции СБЕР с параллельными линиями поддержки/сопротивления",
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
        gridcolor='#EAECEE'
    ),
    plot_bgcolor="white",
    paper_bgcolor="white",
    hoverlabel=dict(
        font_size=14,
        font_family="Arial",
        bgcolor="rgba(255, 255, 255, 0.95)",
        bordercolor="black",
        font_color="black",
    ),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="left",
        x=0.01,
        bgcolor="rgba(255, 255, 255, 0.8)"
    )
)

# ---- 9. Отображаем график ----
fig.show(config={
    "scrollZoom": True,
    "displaylogo": False,
    "modeBarButtonsToAdd": ["toggleSpikelines"],
    "responsive": True
})