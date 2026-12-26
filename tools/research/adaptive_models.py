"""Historical conditional forecasts. No cross-symbol pooling, no execution."""
import json
import pandas as pd
from tools.research.adaptive_replay import OUT


def fit(data):
    keys = ["symbol", "style", "side", "zone", "trend"]
    output = {}
    for key, group in data.groupby(keys):
        train = group[group.split=="train"]
        valid = group[group.split=="holdout"]
        if len(train)<30 or len(valid)<20:
            continue
        record = dict(train=len(train), test=len(valid))
        for name in ("win","target","reversal"):
            # Smoothed frequency, tested on later observations before display.
            p = (train[name].sum()+1)/(len(train)+2)
            record[name+"_error"] = round(float(abs(valid[name].mean()-p)),3)
            record[name] = round(float(p),3) if record[name+"_error"]<=.10 else None
        for name, tolerance in (("remaining",.20),("minutes",60)):
            pred = train[name].median() if name=="minutes" else train[name].mean()
            measured = valid[name].median() if name=="minutes" else valid[name].mean()
            record[name] = round(float(pred),3) if abs(pred-measured)<=tolerance else None
        output["|".join(key)] = record
    return output


if __name__ == "__main__":
    result = fit(pd.read_csv(OUT/"states.csv.gz"))
    (OUT/"forecasts.json").write_text(json.dumps(result,indent=1))
    print(len(result),"historical cohorts")
