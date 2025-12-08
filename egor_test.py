import dash
from dash import dcc, html, Input, Output
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np

# ---- 1. Загружаем CSV ----
df = pd.read_csv("SBER_250101_250630.csv", sep=';')
#df = pd.read_csv("SBER_250529_251129.csv", sep=';')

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

def is_local_min(data, i, window=5):
    if i < window or i >= len(data) - window:
        return False
    return data['<LOW>'].iloc[i] == data['<LOW>'].iloc[i - window:i + window + 1].min()

def is_local_max(data, i, window=5):
    if i < window or i >= len(data) - window:
        return False
    return data['<HIGH>'].iloc[i] == data['<HIGH>'].iloc[i - window:i + window + 1].max()

low_indices = [i for i in range(len(df)) if is_local_min(df, i)]
high_indices = [i for i in range(len(df)) if is_local_max(df, i)]

# ---- Функция для расчёта линии тренда (линейная регрессия) ----
def calculate_trend_line(data, x_col, y_col):
    x = data[x_col].values
    y = data[y_col].values
    A = np.vstack([x, np.ones(len(x))]).T
    slope, intercept = np.linalg.lstsq(A, y, rcond=None)[0]
    trend_line = slope * x + intercept
    return trend_line

# ---- Расчет EMA

def calculate_ema(data, window):
    return data.ewm(span=window, adjust=False).mean()

# ---- Расчет MACD

def calculate_macd(data, fast=12, slow=26, signal=9):
    ema_fast = calculate_ema(data['<CLOSE>'], fast)
    ema_slow = calculate_ema(data['<CLOSE>'], slow)
    macd_line = ema_fast - ema_slow
    signal_line = calculate_ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

# ---- Функция для поиска нисходящего клина

def find_falling_wedge(df, window=20):
    # Ищем локальные минимумы и максимумы
    lows = df['<LOW>'].rolling(window, center=True).min()
    highs = df['<HIGH>'].rolling(window, center=True).max()

    # Находим индексы локальных минимумов и максимумов
    low_indices = df[df['<LOW>'] == lows].index
    high_indices = df[df['<HIGH>'] == highs].index

    # Проверяем, что у нас достаточно точек для анализа
    if len(low_indices) < 3 or len(high_indices) < 3:
        return None, None

    # Берем последние 3 точки для анализа
    last_lows = low_indices[-3:]
    last_highs = high_indices[-3:]

    # Проверяем, что индексы упорядочены по времени
    last_lows = sorted(last_lows)
    last_highs = sorted(last_highs)

    # Рассчитываем наклоны линий поддержки и сопротивления
    x_lows = df.loc[last_lows, 'TIME_DAY'].values
    y_lows = df.loc[last_lows, '<LOW>'].values
    x_highs = df.loc[last_highs, 'TIME_DAY'].values
    y_highs = df.loc[last_highs, '<HIGH>'].values

    # Линейная регрессия для линий поддержки и сопротивления
    slope_low, _ = np.polyfit(x_lows, y_lows, 1)
    slope_high, _ = np.polyfit(x_highs, y_highs, 1)

    # Проверяем условия нисходящего клина:
    # 1. Обе линии имеют отрицательный наклон
    # 2. Наклон линии сопротивления более отрицательный, чем линии поддержки
    if slope_low < 0 and slope_high < 0 and slope_high < slope_low:
        return last_lows, last_highs
    else:
        return None, None

# Функция для поиска двойного дна

def find_double_bottom(df, threshold=0.02):
    # Находим локальные минимумы
    lows = df['<LOW>'].rolling(10, center=True).min()
    low_indices = df[df['<LOW>'] == lows].index

    # Проверяем, что у нас достаточно точек для анализа
    if len(low_indices) < 2:
        return None, None

    # Берем последние 2 минимума
    last_low1 = low_indices[-2]
    last_low2 = low_indices[-1]

    # Проверяем, что второй минимум не ниже первого больше, чем на threshold
    if abs(df.loc[last_low1, '<LOW>'] - df.loc[last_low2, '<LOW>']) / df.loc[last_low1, '<LOW>'] < threshold:
        # Находим локальный максимум между двумя минимумами
        high_between = df.loc[last_low1:last_low2, '<HIGH>'].idxmax()
        return (last_low1, high_between, last_low2)
    else:
        return None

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
        html.Label("Количество пар линий:", style={'fontSize': 30}),
        dcc.Dropdown(
            id='line-count-dropdown',
            options=[{'label': str(count), 'value': count} for count in possible_line_counts],
            value=2,
            clearable=False,
            style={'width': '200px', 'margin': '10px', 'fontSize': 30}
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
            'height': '110vh',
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



    # 1. Рассчитываем MACD
    macd_line, signal_line, histogram = calculate_macd(df)

    # 2. Создаём дополнительный график для MACD
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.2,
        row_heights=[0.7, 0.25]
    )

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

    # Линия поддержки
    fig.add_trace(go.Scatter(
        x=df.loc[low_indices, 'DATETIME'],
        y=df.loc[low_indices, '<LOW>'],
        mode='lines',
        line=dict(color='green', width=1, dash='dot'),
        name='Поддержка'
    ))

    # Линия сопротивления
    fig.add_trace(go.Scatter(
        x=df.loc[high_indices, 'DATETIME'],
        y=df.loc[high_indices, '<HIGH>'],
        mode='lines',
        line=dict(color='red', width=1, dash='dot'),
        name='Сопротивление'
    ))

    trend_line = calculate_trend_line(df, 'TIME_DAY', '<CLOSE>')
    slope = (trend_line[-1] - trend_line[0]) / (df['TIME_DAY'].iloc[-1] - df['TIME_DAY'].iloc[0])
    trend_direction = "восходящий" if slope > 0 else "нисходящий" if slope < 0 else "боковой"

    # Выбираем цвет линии тренда
    trend_color = 'green' if trend_direction == "восходящий" else 'red' if trend_direction == "нисходящий" else 'blue'
    # Добавляем линию тренда на график
    fig.add_trace(go.Scatter(
        x=df['DATETIME'],
        y=trend_line,
        mode='lines',
        line=dict(color=trend_color, width=2, dash='solid'),
        name=f'Линия тренда ({trend_direction})',
        showlegend=True
    ))

    # Добавляем текстовый анализ тренда
    fig.add_annotation(
        x=0.5,
        y=0.95,
        xref="paper",
        yref="paper",
        text=f"Тренд: {trend_direction} (наклон: {slope:.4f})",
        showarrow=False,
        font=dict(size=16, color="black"),
        bgcolor="rgba(255, 255, 255, 0.8)"
    )

    # 1. Ищем нисходящий клин
    wedge_lows, wedge_highs = find_falling_wedge(df)
    if wedge_lows is not None and wedge_highs is not None:
        x_lows = df.loc[wedge_lows, 'DATETIME']
        y_lows = df.loc[wedge_lows, '<LOW>']
        x_highs = df.loc[wedge_highs, 'DATETIME']
        y_highs = df.loc[wedge_highs, '<HIGH>']

        # Добавляем линии клина на график
        fig.add_trace(go.Scatter(
            x=x_lows,
            y=y_lows,
            mode='lines',
            line=dict(color='purple', width=2, dash='dash'),
            name='Нисходящий клин (поддержка)'
        ))
        fig.add_trace(go.Scatter(
            x=x_highs,
            y=y_highs,
            mode='lines',
            line=dict(color='purple', width=2, dash='dash'),
            name='Нисходящий клин (сопротивление)'
        ))

        # Добавляем аннотацию
        fig.add_annotation(
            x=df.loc[wedge_lows[-1], 'DATETIME'],
            y=y_lows.iloc[-1],
            text="Нисходящий клин",
            showarrow=True,
            arrowhead=1,
            ax=20,
            ay=-30,
            font=dict(color='purple')
        )

    # 2. Ищем двойное дно
    double_bottom = find_double_bottom(df)
    if double_bottom is not None:
        low1, high_between, low2 = double_bottom
        x_lows = [df.loc[low1, 'DATETIME'], df.loc[low2, 'DATETIME']]
        y_lows = [df.loc[low1, '<LOW>'], df.loc[low2, '<LOW>']]
        x_high = df.loc[high_between, 'DATETIME']
        y_high = df.loc[high_between, '<HIGH>']

        # Добавляем линии двойного дна на график
        fig.add_trace(go.Scatter(
            x=x_lows,
            y=y_lows,
            mode='markers+lines',
            line=dict(color='blue', width=2),
            marker=dict(color='blue', size=8),
            name='Двойное дно (минимумы)'
        ))
        fig.add_trace(go.Scatter(
            x=[x_high],
            y=[y_high],
            mode='markers',
            marker=dict(color='blue', size=8),
            name='Двойное дно (максимум)'
        ))

        # Добавляем аннотацию
        fig.add_annotation(
            x=df.loc[low2, 'DATETIME'],
            y=y_lows[-1],
            text="Двойное дно",
            showarrow=True,
            arrowhead=1,
            ax=20,
            ay=-30,
            font=dict(color='blue')
        )

    # Добавляем Индикатор MACD
    fig.add_trace(
        go.Scatter(
            x=df['DATETIME'],
            y=macd_line,
            line=dict(color='blue', width=2),
            name='MACD'
        ),
        row=2,
        col=1
    )

    fig.add_trace(
        go.Scatter(
            x=df['DATETIME'],
            y=signal_line,
            line=dict(color='orange', width=2),
            name='Сигнальная линия'
        ),
        row=2,
        col=1
    )

    fig.add_trace(
        go.Bar(
            x=df['DATETIME'],
            y=histogram,
            marker_color=np.where(histogram > 0, 'green', 'red'),
            name='Гистограмма'
        ),
        row=2,
        col=1
    )

    # 6. Настраиваем внешний вид графика
    fig.update_layout(
        xaxis_title="Дата",
        yaxis_title="Цена",
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        hovermode="x unified",
        yaxis=dict(side="right", gridcolor='#EAECEE'),
        plot_bgcolor="white",
        paper_bgcolor="white",
        hoverlabel=dict(
            font_size=20,
            font_family="Arial",
            bgcolor="rgba(255, 255, 255, 0.95)",
            bordercolor="black",
            font_color="black",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.05,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255, 255, 255, 0.8)",
        )
    )

    # 7. Настраиваем ось Y для второго ряда
    fig.update_yaxes(title_text="MACD", row=2, col=1)

    """for idx, (sup_line, res_line) in enumerate(zip(trend_lines_support, trend_lines_resistance)):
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
            name=f'Сопротивл. {idx+1}',
            showlegend=False
        ))"""

    fig.update_layout(
        xaxis_title="Дата",
        yaxis_title="Цена",
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        hovermode="x unified",
        yaxis=dict(side="right", gridcolor='#EAECEE'),
        plot_bgcolor="white",
        paper_bgcolor="white",
        hoverlabel=dict(
            font_size=20,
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
            bgcolor="rgba(255, 255, 255, 0.8)",
        )
    )

    return fig

# ---- 10. Запуск сервера ----
if __name__ == '__main__':
    app.run(debug=True)