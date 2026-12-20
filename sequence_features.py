def features(r):
    f = {}
    names = ("length", "line", "variation", "outcome")

    def put(prefix, key, value=1.0):
        f[prefix + ":" + key] = float(value)

    def count(prefix, key):
        key = prefix + ":" + key
        f[key] = f.get(key, 0.0) + 1.0

    bowler = str(r["bowler"])
    put("A", "bowler=" + bowler)

    for key, value in r["state"].items():
        if isinstance(value, (int, float)):
            put("B", str(key), value)
        else:
            put("B", str(key) + "=" + str(value))
    put("B", "batter=" + str(r["batter"]))
    put("B", "bowler-phase=" + bowler + "|" + str(r["phase"]))

    history = tuple(r.get("history", ()))[-3:]

    def token_features(prefix, token, lag):
        stem = "lag" + str(lag) + "_"
        for i, name in enumerate(names):
            put(prefix, stem + name + "=" + str(token[i]))
        same = str(str(token[4]) == bowler)
        put(prefix, stem + "same-bowler=" + same)

    for lag, token in enumerate(reversed(history), 1):
        if lag == 1:
            token_features("C", token, lag)
        else:
            token_features("D", token, lag)
        put("O", "lag" + str(lag) + "_outcome=" + str(token[3]))

    for token in r.get("previous", ()):
        for i, name in enumerate(names):
            count("E", name + "=" + str(token[i]))

    for token in history:
        for i, name in enumerate(names):
            count("U", name + "=" + str(token[i]))
        count("U", "same-bowler=" + str(str(token[4]) == bowler))

    return f
