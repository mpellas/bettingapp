"""Walk-forward helpers: fit only on weeks before the week being scored."""
import numpy as np, pandas as pd


def weekly(df, min_train_weeks=3, week_col='week'):
    """Yield (week, train_mask, test_mask): train = all earlier weeks, test = that week."""
    wk = sorted(df[week_col].unique())
    for i, w in enumerate(wk):
        if i < min_train_weeks:
            continue
        yield w, (df[week_col] < w).to_numpy(), (df[week_col] == w).to_numpy()


def predict(df, fit, score, min_train_weeks=3, week_col='week'):
    """Out-of-sample predictions: fit(train_df) -> params, score(test_df, params) -> array. Returns a Series aligned to df
    (NaN for the first min_train_weeks weeks)."""
    out = pd.Series(np.nan, index=df.index)
    for w, tr, te in weekly(df, min_train_weeks, week_col):
        out[te] = score(df[te], fit(df[tr]))
    return out
