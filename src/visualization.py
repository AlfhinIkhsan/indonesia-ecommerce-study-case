"""Plotly chart builders for the e-commerce dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.analysis import category_counts

PLOT_TEMPLATE = "plotly_dark"
COLORWAY = ["#43D6CA", "#F28B65", "#A78BFA", "#4FA3D1", "#E4C46A", "#94A3B8"]
PANEL_COLOR = "#171A21"


def empty_figure(title: str) -> go.Figure:
    """Return a placeholder figure with a 'no data' message."""
    figure = go.Figure()
    figure.update_layout(
        template=PLOT_TEMPLATE,
        title=title,
        height=360,
        font={"family": "Arial, sans-serif", "color": "#D8E0E5"},
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=PANEL_COLOR,
        annotations=[
            {
                "text": "Tidak terdapat data pada kriteria yang dipilih",
                "xref": "paper",
                "yref": "paper",
                "showarrow": False,
                "font": {"size": 16, "color": "#82909B"},
            }
        ],
    )
    return figure


def monthly_trend(frame: pd.DataFrame) -> go.Figure:
    """Area + line chart showing monthly payment totals and order counts."""
    if frame.empty:
        return empty_figure("Tren Pembayaran Bulanan")
    trend = (
        frame.groupby("Bulan Mulai")
        .agg(
            pembayaran=("Total Pembayaran (IDR)", "sum"),
            pesanan=("ID Pesanan", "nunique"),
        )
        .reset_index()
        .sort_values("Bulan Mulai")
    )
    figure = go.Figure()
    figure.add_scatter(
        x=trend["Bulan Mulai"],
        y=trend["pembayaran"],
        name="Total pembayaran",
        mode="lines+markers",
        fill="tozeroy",
        fillcolor="rgba(67, 214, 202, 0.20)",
        line={"color": COLORWAY[0], "width": 3},
        marker={"size": 7},
        hovertemplate="Rp %{y:,.0f}<extra>Total pembayaran</extra>",
    )
    figure.add_scatter(
        x=trend["Bulan Mulai"],
        y=trend["pesanan"],
        name="Jumlah pesanan",
        mode="lines+markers",
        yaxis="y2",
        line={"color": COLORWAY[1], "width": 2},
        marker={"size": 6},
        hovertemplate="%{y:,.0f} pesanan<extra>Jumlah pesanan</extra>",
    )
    figure.update_layout(
        template=PLOT_TEMPLATE,
        title="Tren Pembayaran dan Jumlah Pesanan Bulanan",
        height=430,
        xaxis_title="Bulan",
        yaxis_title="Pembayaran (IDR)",
        hovermode="x unified",
        font={"family": "Arial, sans-serif", "color": "#D8E0E5"},
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=PANEL_COLOR,
        margin={"l": 24, "r": 42, "t": 66, "b": 24},
        legend={"orientation": "h", "y": 1.12, "x": 0.01},
        xaxis={"showgrid": False, "linecolor": "#343943"},
        yaxis={"gridcolor": "#2B3039", "zerolinecolor": "#343943"},
        yaxis2={"title": "Jumlah Pesanan", "overlaying": "y", "side": "right", "showgrid": False},
    )
    return figure


def ranked_bar(
    frame: pd.DataFrame,
    dimension: str,
    title: str,
    value_column: str,
    top_n: int | None = None,
) -> go.Figure:
    """Horizontal bar chart ranking *dimension* by *value_column*."""
    if frame.empty:
        return empty_figure(title)
    data = frame.groupby(dimension, as_index=False)[value_column].sum()
    data = data.sort_values(value_column, ascending=True)
    if top_n:
        data = data.tail(top_n)
    figure = go.Figure(go.Bar(
        x=data[value_column],
        y=data[dimension],
        orientation="h",
        marker_color=COLORWAY[0],
        hovertemplate="%{y}<br>%{x:,.0f}<extra></extra>",
    ))
    x_title = "Pembayaran (IDR)" if value_column == "Total Pembayaran (IDR)" else "Jumlah Pesanan"
    figure.update_layout(
        template=PLOT_TEMPLATE,
        title=title,
        height=380,
        xaxis_title=x_title,
        font={"family": "Arial, sans-serif", "color": "#D8E0E5"},
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=PANEL_COLOR,
        margin={"l": 24, "r": 24, "t": 64, "b": 24},
        xaxis={"gridcolor": "#2B3039", "zerolinecolor": "#343943"},
        yaxis={"title": dimension, "gridcolor": "#2B3039"},
        showlegend=False,
    )
    return figure


def category_frequency(frame: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of the top-10 product categories by order count."""
    if frame.empty:
        return empty_figure("Kategori Produk dalam Pesanan")
    data = (
        category_counts(frame)
        .sort_values(ascending=True)
        .tail(10)
        .rename("Jumlah Pesanan")
        .reset_index()
    )
    figure = go.Figure(go.Bar(
        x=data["Jumlah Pesanan"],
        y=data["Kategori Produk"],
        orientation="h",
        marker_color=COLORWAY[2],
        hovertemplate="%{y}<br>%{x} pesanan<extra></extra>",
    ))
    figure.update_layout(
        template=PLOT_TEMPLATE,
        title="10 Kategori Produk Teratas",
        height=380,
        xaxis_title="Jumlah Pesanan",
        yaxis_title="Kategori Produk",
        font={"family": "Arial, sans-serif", "color": "#D8E0E5"},
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=PANEL_COLOR,
        margin={"l": 24, "r": 24, "t": 64, "b": 24},
        xaxis={"gridcolor": "#2B3039", "zerolinecolor": "#343943"},
        yaxis={"gridcolor": "#2B3039"},
        showlegend=False,
    )
    return figure


def payment_donut(frame: pd.DataFrame) -> go.Figure:
    """Donut chart showing payment-value composition by payment method."""
    if frame.empty:
        return empty_figure("Metode Pembayaran")
    data = frame.groupby("Metode Pembayaran", as_index=False)["Total Pembayaran (IDR)"].sum()
    data = data.sort_values("Total Pembayaran (IDR)", ascending=False)
    if len(data) > 6:
        others = data.iloc[5:]["Total Pembayaran (IDR)"].sum()
        data = data.head(5).copy().reset_index(drop=True)
        data.loc[len(data)] = ["Lainnya", others]
    figure = go.Figure(go.Pie(
        labels=data["Metode Pembayaran"],
        values=data["Total Pembayaran (IDR)"],
        hole=0.45,
        marker={"colors": COLORWAY, "line": {"color": PANEL_COLOR, "width": 3}},
        textfont={"color": "#F2F5F7"},
        hovertemplate="%{label}<br>Rp %{value:,.0f} (%{percent})<extra></extra>",
    ))
    figure.update_layout(
        template=PLOT_TEMPLATE,
        title="Komposisi Nilai Pembayaran",
        height=380,
        colorway=COLORWAY,
        font={"family": "Arial, sans-serif", "color": "#D8E0E5"},
        paper_bgcolor=PANEL_COLOR,
        margin={"l": 24, "r": 24, "t": 64, "b": 24},
        legend={"orientation": "h", "y": -0.08, "x": 0.1},
    )
    return figure


def status_donut(frame: pd.DataFrame) -> go.Figure:
    """Donut chart showing order-count composition by order status."""
    if frame.empty:
        return empty_figure("Status Pesanan")
    data = frame.groupby("Status Pesanan")["ID Pesanan"].nunique().sort_values(ascending=False)
    figure = go.Figure(go.Pie(
        labels=data.index,
        values=data.values,
        hole=0.45,
        marker={"colors": COLORWAY, "line": {"color": PANEL_COLOR, "width": 3}},
        textfont={"color": "#F2F5F7"},
        hovertemplate="%{label}<br>%{value:,} pesanan (%{percent})<extra></extra>",
    ))
    figure.update_layout(
        template=PLOT_TEMPLATE,
        title="Komposisi Status Pesanan",
        height=380,
        font={"family": "Arial, sans-serif", "color": "#D8E0E5"},
        paper_bgcolor=PANEL_COLOR,
        margin={"l": 24, "r": 24, "t": 64, "b": 24},
        legend={"orientation": "h", "y": -0.08, "x": 0.1},
    )
    return figure
