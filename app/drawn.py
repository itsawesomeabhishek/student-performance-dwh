"""Our own drawn charts. Each function turns numbers into HTML; the looks are in assets/style.css."""
from shared import RESULTS, drawing, picture, share_out


def people_rows(names, shares):
    """20 people for each row. One person stands for 5 in every 100 enrolments."""
    rows = ""
    for name, share in zip(names, shares):
        crowd = [result for result, count in share_out(share, 20).items() for _ in range(count)]
        people = "".join(picture(f"{result.lower()}{n % 6}") for n, result in enumerate(crowd))
        notes = "".join(f'<li><i class="{RESULTS[result][0]}"></i>{result} {value:.0f}%</li>' for result, value in share.items())
        rows += f"<div><h4>{name}</h4><div class='row'>{people}</div><ul>{notes}</ul></div>"
    return f'<div class="people-rows">{rows}<p class="key-note">One person = 5 in every 100 enrolments (rounded).</p></div>'


def race(names, values, average, average_name):
    """The further a student has walked, the more students passed."""
    lanes = "".join(
        f'<li style="--v:{value}"><b>{name}</b><div>{picture(f"mood{min(int(value // 20), 4)}")}<strong>{value:.1f}%</strong></div></li>'
        for name, value in zip(names, values))
    return f'<div class="race" style="--avg:{average}"><p><span>{average_name} {average:.1f}%</span></p><ol>{lanes}</ol></div>'


def honeycomb(table, names):
    """One cell for each course and term. More honey colour means more students passed."""
    low, high = table.min().min(), table.max().max()
    cells = "<span></span>" + "".join(f"<b>{name}</b>" for name in names)
    for course, row in table.iterrows():
        cells += f"<b>{course}</b>" + "".join(
            '<i class="empty">not run</i>' if value != value else f'<i style="--deep:{100 * (value - low) / (high - low):.0f}%">{value:.0f}%</i>' for value in row)
    return f'<div class="honeycomb" style="--columns:{len(names)}">{cells}</div>'


def week_flight(values, unit, word, half=None):
    """One column for each week, with a bee flying over them. Below `half` a column turns red."""
    top = 100 if unit == "%" else max(max(values), 1)
    columns = "".join(
        f'<i class="{"low" if half and value < half else ""}" style="--h:{100 * value / top:.1f}%" tabindex="0"><em>Week {week}: {value:,.0f}{unit} {word}</em></i>'
        for week, value in enumerate(values, 1))
    note = f"<span>Red weeks are under {half}%.</span>" if half else ""
    return (f'<div class="flight">{drawing("courier")}<div class="columns">{columns}</div>'
            f'<p><span>week 1</span>{note}<span>week {len(values)}</span></p></div>')


def jars(names, values, unit, notes=None):
    """A full jar is 100."""
    notes = notes if notes is not None else [""] * len(names)
    return '<div class="jars">' + "".join(
        f'<div><b>{value:.0f}{unit}</b><i style="--h:{value:.1f}%"></i><span>{name}<small>{note}</small></span></div>'
        for name, value, note in zip(names, values, notes)) + "</div>"


def flagged_people(count):
    """100 people in four groups: flagged or not, and passed or not."""
    people = share_out({name: 100 * n / sum(count.values()) for name, n in count.items()}, 100)
    groups = [("right", "Flagged, and did fail or leave", "a correct flag", "fail"), ("missed", "Not flagged, but failed or left", "missed", "fail"),
              ("wrong", "Flagged, but passed", "a false alarm", "pass"), ("calm", "Not flagged, and passed", "correctly left alone", "pass")]
    return '<div class="flag-groups">' + "".join(
        f'<div class="{"flag" if name in ("right", "wrong") else ""}"><h4><b>{people[name]}</b>{title}<small>{meaning}: {count[name]:,}</small></h4>'
        f'<div>{"".join(picture(f"{face}{n % 6}") for n in range(people[name]))}</div></div>' for name, title, meaning, face in groups) + "</div>"


def report_cards(names, scores):
    """One stamped paper for each mark. Green is a pass and red is under 40."""
    return '<div class="papers">' + "".join(
        f'<div><span>{name}</span><b class="{"lime" if score >= 40 else "coral"}">{score:.0f}</b><small>{"passed" if score >= 40 else "under 40"}</small></div>'
        for name, score in zip(names, scores)) + "</div>"
