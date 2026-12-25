"""The Python charts, made with Matplotlib and Seaborn. The app also shows these functions as the chart's code."""
import seaborn as sns
from matplotlib.figure import Figure

sns.set_theme(style="whitegrid")
COLOURS = {"Distinction": "tab:blue", "Pass": "tab:green", "Fail": "tab:red", "Withdrawn": "tab:gray"}
COURSES = dict(zip(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG"], sns.color_palette("tab10")))


def new_chart(height=4.4):
    # Figure() and not plt.subplots(): pyplot is shared by all visitors of a web app, which can mix up their charts
    return Figure(figsize=(9, height), layout="constrained", dpi=160).subplots()


def results_by_term(kpis, names):
    parts = {"Distinction": kpis.distinction_rate, "Pass": kpis.pass_rate - kpis.distinction_rate,
             "Fail": kpis.fail_rate, "Withdrawn": kpis.withdrawal_rate}
    ax, start = new_chart(), 0
    for result, share in parts.items():
        bars = ax.barh(names, share, left=start, color=COLOURS[result], label=result)
        ax.bar_label(bars, fmt="%.0f%%", label_type="center", color="white", weight="bold")
        start = start + share
    ax.invert_yaxis()
    ax.set(xlabel="Share of enrolments (%)", xlim=(0, 100))
    ax.legend(ncols=4, loc="lower center", bbox_to_anchor=(0.5, 1), frameon=False)
    return ax.figure


def ranked_bars(names, values, average, average_name):
    ax = new_chart(1.4 + 0.42 * len(names))
    sns.barplot(x=values.to_numpy(), y=names.to_numpy(), color="tab:blue", ax=ax)
    ax.bar_label(ax.containers[0], fmt="%.1f%%", padding=4, bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.axvline(average, color="tab:red", linestyle="--", label=f"{average_name}: {average:.1f}%", zorder=1.5)
    ax.set(xlabel="Pass rate (%)", ylabel="", xlim=(0, 100))
    ax.legend(loc="lower right")
    return ax.figure


def course_term_map(table, names):
    ax = new_chart(5)
    sns.heatmap(table, annot=True, fmt=".0f", cmap="YlGnBu", linewidths=1, xticklabels=names, cbar_kws={"label": "Pass rate (%)"}, ax=ax)
    ax.set(xlabel="Term", ylabel="Course")
    ax.tick_params(axis="y", rotation=0)
    ax.grid(visible=False)
    return ax.figure


def weekly_activity(weeks, chosen):
    ax = new_chart(4.8)
    for course, rows in weeks.groupby("code_module"):
        on = course == chosen
        ax.plot(rows.week + 1, rows.active_pct, color=COURSES[course], label=course, linewidth=3 if on else 1.3, alpha=1 if on else 0.5, zorder=3 if on else 2)
    ax.set(xlabel="Course week", ylabel="Active students (%)", ylim=(0, 100))
    ax.legend(title="Course", loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
    return ax.figure


def activity_bands(bands, column, name):
    ax = new_chart()
    sns.barplot(data=bands, x="band_label", y=column, color="tab:blue", ax=ax)
    ax.bar_label(ax.containers[0], fmt="%.0f", padding=2)
    ax.set(xlabel="Weeks active", ylabel=name, ylim=(0, 105))
    return ax.figure


def alarm_map(count):
    ax = new_chart(4)
    table = [[count["right"], count["missed"]], [count["wrong"], count["calm"]]]
    sns.heatmap(table, annot=True, fmt=",d", cmap="Blues", linewidths=1, annot_kws={"size": 16}, cbar_kws={"label": "Enrolments"},
                xticklabels=["Flagged", "Not flagged"], yticklabels=["Failed or left", "Passed"], ax=ax)
    ax.set(xlabel="What the rule said", ylabel="What really happened")
    ax.tick_params(axis="y", rotation=0)
    ax.grid(visible=False)
    return ax.figure


def assessment_bars(rows, column, name, levels=()):
    ax = new_chart()
    sns.barplot(data=rows, x="label", y=column, color="tab:blue", ax=ax)
    ax.bar_label(ax.containers[0], fmt="%.0f%%", padding=2)
    for level, limit in levels:
        ax.axhline(limit, color="tab:red", linestyle="--", linewidth=1)
        ax.text(1.005, limit, f"level {level}", transform=ax.get_yaxis_transform(), va="center", color="tab:red")
    ax.set(xlabel="", ylabel=name, ylim=(0, 108))
    ax.tick_params(axis="x", rotation=45 if len(rows) > 9 else 0)
    return ax.figure


def student_clicks(weeks, total_weeks):
    ax = new_chart(3.8)
    ax.bar(weeks.week + 1, weeks.clicks, color="tab:blue")
    ax.set(xlabel="Course week", ylabel="Clicks", xlim=(0.4, total_weeks + 0.6))
    ax.grid(axis="x", visible=False)
    return ax.figure


def student_scores(scores):
    ax = new_chart(3.8)
    sns.barplot(data=scores, x="label", y="score", color="tab:blue", ax=ax)
    ax.bar_label(ax.containers[0], fmt="%.0f", padding=2)
    ax.axhline(40, color="tab:red", linestyle="--", label="Pass mark: 40")
    ax.set(xlabel="", ylabel="Score", ylim=(0, 108))
    ax.tick_params(axis="x", rotation=45 if len(scores) > 9 else 0)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), frameon=False)
    return ax.figure


def pass_and_leave(rows, names):
    ax = new_chart()
    table = rows.assign(term=names).melt("term", ["pass_rate", "withdrawal_rate"], var_name="kind", value_name="share")
    table["kind"] = table.kind.map({"pass_rate": "Passed", "withdrawal_rate": "Left early"})
    sns.barplot(data=table, x="term", y="share", hue="kind", palette=["tab:green", "tab:gray"], ax=ax)
    for bars in ax.containers:
        ax.bar_label(bars, fmt="%.0f%%", padding=2)
    ax.set(xlabel="", ylabel="Share of enrolments (%)", ylim=(0, 100))
    ax.legend(ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1), frameon=False)
    return ax.figure
