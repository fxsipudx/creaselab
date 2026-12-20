from cricket import balls


def events(matches, labels):
    for mid, m in matches:
        info = m.get("info", {})
        dates = info.get("dates") or []
        if not dates or dates[0][:4] != dates[-1][:4]:
            continue
        year = int(dates[0][:4])
        if not 2019 <= year <= 2024:
            continue
        people = info.get("registry", {}).get("people", {})
        last_inn = None
        for inn, over, ball in balls(m):
            if inn != last_inn:
                last_inn = inn
                score = lost = legal = ordinal = 0
                history, previous, current = [], (), []
                last_over = over
            if over != last_over:
                previous, current, ordinal, last_over = tuple(current), [], 0, over
            ordinal += 1
            extras = ball.get("extras", {})
            total = ball.get("runs", {}).get("total", 0)
            illegal = bool(extras.get("wides") or extras.get("noballs"))
            wickets = [
                w for w in ball.get("wickets", []) if w.get("kind") != "retired hurt"
            ]
            if wickets:
                outcome = "wicket"
            elif illegal:
                outcome = "illegal"
            elif total == 0:
                outcome = "dot"
            elif total >= 4:
                outcome = "boundary"
            else:
                outcome = "rotate"
            bowler_id = people[ball["bowler"]]
            batter_id = people[ball["batter"]]
            key = (mid, inn + 1, over + 1, ordinal)
            label = labels.get(key) or {}
            fields = ("length", "line", "variation")
            token = tuple(label.get(k) or "?" for k in fields) + (outcome, bowler_id)
            targets = {k: label.get(k, "") for k in fields}
            phase = 0 if over < 6 else 1 if over < 15 else 2
            state = {
                "innings": str(inn),
                "over": str(over),
                "phase": str(phase),
                "wickets": str(lost),
                "ball": str(legal % 6),
                "score": score / 200,
                "legal": legal / 120,
            }
            yield {
                "id": mid,
                "year": year,
                "inn": inn,
                "over": over,
                "ordinal": ordinal,
                "bowler": bowler_id,
                "batter": batter_id,
                "phase": phase,
                "state": state,
                "history": tuple(history[-3:]),
                "previous": previous,
                "targets": targets,
            }
            score += total
            lost += len(wickets)
            legal += not illegal
            history.append(token)
            current.append(token)
