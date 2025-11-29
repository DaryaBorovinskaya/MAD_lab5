import dash
from dash import dcc, html, Input, Output
import pandas as pd
import plotly.graph_objects as go
import numpy as np

# ---- 1. Загружаем CSV ----
df = pd.read_csv("SBER_250529_251129.csv", sep=';')

df['DATETIME'] = pd.to_datetime(
    df['<DATE>'] + ' ' + df['<TIME>'],
    format='%d/%m/%y %H:%M'
)

# ---- 2. Готовим данные ----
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

# ---- 4. Параметры ----
swing_overlap = 1  # фиксированное перекрытие
df['TIME_DAY'] = (df['DATETIME'] - df['DATETIME'].min()).dt.days

# ---- 5. Функция для построения параллельных линий ----
def create_parallel_trend_lines(swing_low_indices, swing_high_indices, data, time_col, low_col, high_col):
    if len(swing_low_indices) < 2 or len(swing_high_indices) < 2:
        return [np.nan] * len(data), [np.nan] * len(data)

    x_low = [data[time_col].iloc[swing_low_indices[0]], data[time_col].iloc[swing_low_indices[-1]]]
    y_low = [data[low_col].iloc[swing_low_indices[0]], data[low_col].iloc[swing_low_indices[-1]]]

    x_high = [data[time_col].iloc[swing_high_indices[0]], data[time_col].iloc[swing_high_indices[-1]]]
    y_high = [data[high_col].iloc[swing_high_indices[0]], data[high_col].iloc[swing_high_indices[-1]]]

    slope_low = (y_low[1] - y_low[0]) / (x_low[1] - x_low[0])
    slope_high = (y_high[1] - y_high[0]) / (x_high[1] - x_high[0])
    avg_slope = (slope_low + slope_high) / 2

    x_start = (x_low[0] + x_high[0]) / 2
    y_start = (y_low[0] + y_high[0]) / 2

    trend_line = avg_slope * (data[time_col] - x_start) + y_start

    offset_support = y_low[0] - (avg_slope * (x_low[0] - x_start) + y_start)
    offset_resistance = y_high[0] - (avg_slope * (x_high[0] - x_start) + y_start)

    support_line = trend_line + offset_support
    resistance_line = trend_line + offset_resistance

    return support_line, resistance_line

# ---- 6. Функция построения линий по swing_window_size ----
def build_lines_for_window_size(swing_window_size):
    trend_lines_support = []
    trend_lines_resistance = []

    for i in range(0, len(swing_lows) - swing_window_size + 1, swing_window_size - swing_overlap):
        swing_segment_low = swing_lows[i:i + swing_window_size]
        start_time = df['TIME_DAY'].iloc[swing_segment_low[0]]
        end_time = df['TIME_DAY'].iloc[swing_segment_low[-1]]

        swing_segment_high = [idx for idx in swing_highs if start_time <= df['TIME_DAY'].iloc[idx] <= end_time]

        if len(swing_segment_high) >= 2:
            sup_line, res_line = create_parallel_trend_lines(
                swing_segment_low, swing_segment_high, df, 'TIME_DAY', '<LOW>', '<HIGH>'
            )
            trend_lines_support.append(sup_line)
            trend_lines_resistance.append(res_line)

    return trend_lines_support, trend_lines_resistance

# ---- 7. Подготовка списка возможных значений для combobox ----
max_lines = len(swing_lows) - 1
possible_line_counts = []
for window in range(2, len(swing_lows) + 1):
    _, res_lines = build_lines_for_window_size(window)
    count = len(res_lines)
    if count not in possible_line_counts:
        possible_line_counts.append(count)

possible_line_counts = sorted(possible_line_counts, reverse=True)
if 1 not in possible_line_counts:
    possible_line_counts.append(1)

# ---- 8. Создание Dash-приложения ----
app = dash.Dash(__name__)

app.layout = html.Div([
    html.H1("Акции СБЕР с линиями поддержки/сопротивления", style={'textAlign': 'center'}),

    html.Div([
        html.Label("Количество пар линий:", style={'fontSize': 16}),
        dcc.Dropdown(
            id='line-count-dropdown',
            options=[{'label': str(count), 'value': count} for count in possible_line_counts],
            value=2,
            clearable=False,
            style={'width': '200px', 'margin': '10px'}
        )
    ], style={
        'display': 'flex',
        'alignItems': 'center',
        'justifyContent': 'flex-start',  # <-- Прижимаем содержимое к левому краю
        'margin': '20px'
    }),

    dcc.Graph(
        id='candlestick-chart',
        style={
            'width': '98vw',
            'height': '85vh',
        }
    )
])

# ---- 9. Callback для обновления графика ----
@app.callback(
    Output('candlestick-chart', 'figure'),
    [Input('line-count-dropdown', 'value')]
)
def update_graph(selected_line_count):
    # Подбор swing_window_size под выбранное количество линий
    best_window = 2
    best_count = 0
    for window in range(2, len(swing_lows) + 1):
        _, res_lines = build_lines_for_window_size(window)
        count = len(res_lines)
        if count == selected_line_count:
            best_window = window
            best_count = count
            break
        elif count < selected_line_count and count > best_count:
            best_window = window
            best_count = count

    # Построение линий
    trend_lines_support, trend_lines_resistance = build_lines_for_window_size(best_window)

    # Создание графика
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

    for idx, (sup_line, res_line) in enumerate(zip(trend_lines_support, trend_lines_resistance)):
        fig.add_trace(go.Scatter(
            x=df['DATETIME'],
            y=sup_line,
            mode='lines',
            line=dict(color='green', dash='dot', width=1),
            name=f'Поддержка {idx+1}',
            showlegend=False
        ))
        fig.add_trace(go.Scatter(
            x=df['DATETIME'],
            y=res_line,
            mode='lines',
            line=dict(color='red', dash='dot', width=1),
            name=f'Сопротивление {idx+1}',
            showlegend=False
        ))

    fig.update_layout(
        title={
            'text': f"Акции СБЕР с параллельными линиями (линий: {len(trend_lines_support)})",
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 24, 'color': '#2C3E50'}
        },
        xaxis_title="Дата",
        yaxis_title="Цена",
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        hovermode="x unified",
        yaxis=dict(side="right", gridcolor='#EAECEE'),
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

    return fig

# ---- 10. Запуск сервера ----
if __name__ == '__main__':
    app.run(debug=True)