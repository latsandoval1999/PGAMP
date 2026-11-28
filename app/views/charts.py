import plotly.graph_objects as go

from portal import rubric


def radar(series):
    """series: {label: scores dict}. Radar of section percentages (Annex D.2 summary tab)."""
    labels = [f"S{s['number']} {s['title'][:22]}" for s in rubric.sections()]
    fig = go.Figure()
    for name, scores in series.items():
        vals = [rubric.section_pct(s, scores) or 0 for s in rubric.sections()]
        fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=labels + labels[:1], name=name, fill="toself", opacity=0.55))
    fig.add_trace(go.Scatterpolar(r=[50] * (len(labels) + 1), theta=labels + labels[:1], name="50% threshold",
                                  line=dict(dash="dash", color="#B8322A"), mode="lines"))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100], ticksuffix="%")), height=480,
                      margin=dict(l=40, r=40, t=30, b=30), legend=dict(orientation="h"))
    return fig
