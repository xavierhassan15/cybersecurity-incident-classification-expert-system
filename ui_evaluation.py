"""Model Evaluation tab for Topic 20.

Shows real numbers read from results_metrics.txt (via evaluation.py).
Built with plain Streamlit widgets only. Nothing is invented here.
"""

import pandas as pd
import streamlit as st

from evaluation import (
    BENCHMARK_NOTE,
    KDDTEST_EXPLANATION,
    class_table_data,
    comparison_table_data,
    format_percent,
    load_evaluation,
)


def render_evaluation_tab():
    """Draw the Model Evaluation tab."""
    st.subheader("Model Evaluation")

    results = load_evaluation()
    if results is None:
        st.info(
            "results_metrics.txt not found or incomplete. "
            "Run train_model.py (or the Colab notebook) to create it."
        )
        return

    # Both accuracy numbers are always shown together.
    st.markdown(f"**Chosen model: {results['chosen_model']}**")
    left, right = st.columns(2)
    left.metric("Accuracy - random 80/20 split",
                format_percent(results["split_accuracy"]))
    right.metric("Accuracy - separate KDDTest+ file",
                 format_percent(results["kddtest_accuracy"]))

    # Why the second number is lower.
    st.info(KDDTEST_EXPLANATION)
    if results["unseen_rows"] > 0:
        st.caption(
            f"{results['unseen_rows']:,} KDDTest+ rows belong to attack types "
            "not in our five classes. They are labelled 'Other' and the model "
            "cannot predict them, so they count as wrong."
        )

    # Model comparison table.
    st.markdown("**Model comparison (same 40,000-row data, same two tests)**")
    if results["comparison"]:
        st.dataframe(pd.DataFrame(comparison_table_data(results)),
                     hide_index=True)
    else:
        st.caption("No comparison table in results_metrics.txt yet.")

    # Per-class scores for the chosen model.
    st.markdown("**Per-class scores - random 80/20 split**")
    st.dataframe(pd.DataFrame(class_table_data(results["split_classes"])),
                 hide_index=True)
    st.markdown("**Per-class scores - KDDTest+**")
    st.dataframe(pd.DataFrame(class_table_data(results["kddtest_classes"])),
                 hide_index=True)

    st.caption(BENCHMARK_NOTE)
