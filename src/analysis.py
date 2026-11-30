"""Descriptive shipment analysis for an already-loaded pandas DataFrame.

In a notebook where ``df`` already exists, run:

    from analysis import analyze_dataframe
    analyze_dataframe(df)

Or run this file's contents in a cell and call ``analyze_dataframe(df)``.
"""
import pandas as pd


def _print_distribution(series, title):
    """Print category counts and percentages, including missing values."""
    counts = series.value_counts(dropna=False)
    percentages = series.value_counts(dropna=False, normalize=True).mul(100)
    result = pd.DataFrame({"count": counts, "percentage": percentages.round(2)})
    result.loc["TOTAL"] = {"count": len(series), "percentage": 100.0}
    result.index.name = series.name
    print(f"\n{title} (percent of all rows)")
    print(result.to_string())


def _print_status_rates(data, group_column, groups=None):
    """Print selected status percentages, using all rows in each group as base."""
    statuses = [
        "Delivered_On_Time",
        "Delivered_SLA_Breach",
        "Damaged_Exception",
    ]
    if groups is None:
        groups = data[group_column].dropna().unique()

    print(f"\n{group_column}: delivery status percentages (within each group)")
    for group in groups:
        subset = data.loc[data[group_column].eq(group), "shipment_status"]
        denominator = len(subset)
        if denominator == 0:
            print(f"{group}: no rows")
            continue
        print(f"{group} (n={denominator:,})")
        for status in statuses:
            count = int(subset.eq(status).sum())
            print(f"  {status}: {count:,} ({count / denominator * 100:.2f}%)")
        selected_total = int(subset.isin(statuses).sum())
        print(
            f"  TOTAL: {selected_total:,} "
            f"({selected_total / denominator * 100:.2f}%)"
        )


def _plot_grouped_status_percentages(data, group_column, title, rename_groups=None):
    """Show the percentage split of every shipment status within each group."""
    import matplotlib.pyplot as plt

    plot_data = data[[group_column, "shipment_status"]].copy()
    plot_data[group_column] = plot_data[group_column].fillna("(Missing)").astype(str)
    plot_data["shipment_status"] = plot_data["shipment_status"].fillna("(Missing)").astype(str)
    if rename_groups:
        plot_data[group_column] = plot_data[group_column].replace(rename_groups)

    percentages = pd.crosstab(
        plot_data[group_column], plot_data["shipment_status"], normalize="index"
    ).mul(100)
    ax = percentages.plot(
        kind="barh",
        stacked=True,
        figsize=(11, max(4, 0.65 * len(percentages))),
        colormap="Set2",
        edgecolor="white",
        linewidth=0.5,
    )
    ax.set_title(title, fontsize=14, weight="bold", pad=12)
    ax.set_xlabel("Shipments within group (%)")
    ax.set_ylabel("")
    ax.set_xlim(0, 100)
    ax.xaxis.grid(True, linestyle="--", alpha=0.3)
    ax.set_axisbelow(True)
    ax.legend(title="Shipment status", bbox_to_anchor=(1.02, 1), loc="upper left")
    plt.tight_layout()
    plt.show()


def _plot_carrier_destination_breach(data):
    """Heatmap of SLA breach percentages for each carrier at each destination."""
    import matplotlib.pyplot as plt

    plot_data = data[["destination_hub", "carrier_partner_name", "shipment_status"]].copy()
    plot_data["destination_hub"] = plot_data["destination_hub"].fillna("(Missing)").astype(str)
    plot_data["carrier_partner_name"] = (
        plot_data["carrier_partner_name"].fillna("(Missing)").astype(str)
        .replace({"Internal_Fleet_Ops": "Company_Owned"})
    )
    plot_data["is_sla_breach"] = plot_data["shipment_status"].eq("Delivered_SLA_Breach")

    # Each cell is breaches / all shipments for that carrier at that destination.
    rates = plot_data.pivot_table(
        index="destination_hub",
        columns="carrier_partner_name",
        values="is_sla_breach",
        aggfunc="mean",
    ).mul(100)
    fig_width = max(9, 1.15 * len(rates.columns))
    fig_height = max(4, 0.65 * len(rates.index))
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    image = ax.imshow(rates, aspect="auto", cmap="RdYlGn_r", vmin=0, vmax=100)
    ax.set_xticks(range(len(rates.columns)), rates.columns, rotation=35, ha="right")
    ax.set_yticks(range(len(rates.index)), rates.index)
    ax.set_xlabel("Carrier partner")
    ax.set_ylabel("Destination hub")
    ax.set_title("SLA Breach Percentage by Carrier and Destination", weight="bold", pad=12)
    for row in range(len(rates.index)):
        for column in range(len(rates.columns)):
            value = rates.iloc[row, column]
            if pd.notna(value):
                ax.text(column, row, f"{value:.1f}%", ha="center", va="center", fontsize=8)
    colorbar = fig.colorbar(image, ax=ax, pad=0.02)
    colorbar.set_label("Delivered_SLA_Breach (%)")
    fig.tight_layout()
    plt.show()


def _plot_sla_boxplot(sla):
    """Display a styled horizontal boxplot of numeric SLA targets."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 3.8))
    box = ax.boxplot(
        sla,
        vert=False,
        patch_artist=True,
        showmeans=True,
        meanprops={
            "marker": "D",
            "markerfacecolor": "#f59e0b",
            "markeredgecolor": "#7c2d12",
            "markersize": 7,
        },
        medianprops={"color": "#7c3aed", "linewidth": 2.5},
        whiskerprops={"color": "#475569", "linewidth": 1.5},
        capprops={"color": "#475569", "linewidth": 1.5},
        flierprops={
            "marker": "o",
            "markerfacecolor": "#94a3b8",
            "markeredgecolor": "none",
            "markersize": 4,
            "alpha": 0.55,
        },
    )
    box["boxes"][0].set_facecolor("#bfdbfe")
    box["boxes"][0].set_edgecolor("#2563eb")
    box["boxes"][0].set_linewidth(1.5)
    ax.set_yticks([1], ["SLA target"])
    ax.set_xlabel("Target hours", fontsize=11)
    ax.set_title("Distribution of Shipment SLA Targets", fontsize=14, weight="bold", pad=12)
    ax.xaxis.grid(True, linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=10)
    ax.text(
        0.99, 0.92,
        f"n = {len(sla):,}   |   median = {sla.median():.1f} h   |   mean = {sla.mean():.1f} h",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        color="#334155",
    )
    fig.tight_layout()
    plt.show()


def _plot_destination_hub_share(data):
    """Pie chart of destination shipment counts and their dataset percentages."""
    import matplotlib.pyplot as plt

    counts = data["destination_hub"].fillna("(Missing)").value_counts(dropna=False)
    total = int(counts.sum())
    if total == 0:
        print("No destination hub values available for the pie chart.")
        return

    fig, ax = plt.subplots(figsize=(9, 7))
    ax.pie(
        counts.values,
        labels=counts.index.astype(str),
        autopct=lambda percent: f"{percent:.1f}%\n({int(round(percent * total / 100)):,})",
        startangle=90,
        counterclock=False,
        pctdistance=0.68,
        labeldistance=1.08,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
        textprops={"fontsize": 9},
    )
    ax.set_title("Destination Hub Share of Shipments", fontsize=14, weight="bold", pad=14)
    ax.axis("equal")
    fig.tight_layout()
    plt.show()


def analyze_dataframe(df):
    """Print the requested shipment distributions, SLA stats, and comparisons."""
    required = {
        "shipment_status", "corridor_type", "fleet_ownership",
        "sla_target_hours", "carrier_partner_name", "origin_hub",
        "destination_hub",
    }
    missing = required.difference(df.columns)
    if missing:
        raise KeyError(f"DataFrame is missing required columns: {', '.join(sorted(missing))}")
    if df.empty:
        print("The DataFrame has no rows to analyze.")
        return

    print(f"Analyzing {len(df):,} shipment rows")

    # Descriptive analysis: overall distributions.
    for column in (
        "shipment_status",
        "corridor_type",
        "fleet_ownership",
        "origin_hub",
        "destination_hub",
    ):
        _print_distribution(df[column], column)

    # 4: numeric summary and boxplot (quartiles are 25th and 75th percentiles).
    sla = pd.to_numeric(df["sla_target_hours"], errors="coerce").dropna()
    print("\nsla_target_hours summary (hours)")
    if sla.empty:
        print("No numeric SLA target values available.")
    else:
        summary = pd.Series({
            "mean": sla.mean(),
            "median": sla.median(),
            "lowest": sla.min(),
            "highest": sla.max(),
            "first_quarter (25%)": sla.quantile(0.25),
            "third_quarter (75%)": sla.quantile(0.75),
        })
        print(summary.to_string(float_format=lambda value: f"{value:.2f}"))
    # 5–8 and 10: each selected status percentage uses all rows in that group.
    _print_status_rates(
        df,
        "corridor_type",
        ["Intra_City_LastMile", "Inter_City_Linehaul", "Cross_Border_Freight"],
    )
    _print_status_rates(df, "fleet_ownership", ["Third_Party_Partner", "Company_Owned"])
    _print_status_rates(df, "carrier_partner_name")

    # Hub status breakdowns.
    _print_status_rates(df, "origin_hub")
    _print_status_rates(df, "destination_hub")

    # Charts are grouped at the end; show the SLA boxplot first.
    if not sla.empty:
        try:
            _plot_sla_boxplot(sla)
        except ImportError:
            print("Install matplotlib to display the SLA boxplot.")

    _plot_destination_hub_share(df)

    # Requested charts: status mix within each corridor and carrier.
    _plot_grouped_status_percentages(
        df,
        "corridor_type",
        "Delivery Status Percentage by Corridor Type",
    )
    _plot_grouped_status_percentages(
        df,
        "carrier_partner_name",
        "Delivery Status Percentage by Carrier Partner",
        rename_groups={"Internal_Fleet_Ops": "Company_Owned"},
    )
    _plot_grouped_status_percentages(
        df,
        "destination_hub",
        "Delivery Status Percentage by Destination Hub",
    )

    carrier_destination = df[["destination_hub", "carrier_partner_name"]].copy()
    carrier_destination["destination_hub"] = carrier_destination["destination_hub"].fillna("(Missing)").astype(str)
    carrier_destination["carrier_partner_name"] = (
        carrier_destination["carrier_partner_name"].fillna("(Missing)").astype(str)
        .replace({"Internal_Fleet_Ops": "Company_Owned"})
    )
    carrier_destination["destination_carrier"] = (
        carrier_destination["destination_hub"] + " | "
        + carrier_destination["carrier_partner_name"]
    )
    chart_data = df.copy()
    chart_data["destination_carrier"] = carrier_destination["destination_carrier"]
    _plot_carrier_destination_breach(df)


if __name__ == "__main__":
    print("Import analyze_dataframe into the notebook that contains df, then call analyze_dataframe(df).")
