def detect_anomalies(expenses: list) -> list:
    """
    Takes a list of expense records and returns the IDs
    of expenses that are flagged as anomalies.

    How it works:
    - Converts expenses to a DataFrame
    - Groups by category to understand normal spending per category
    - Runs Isolation Forest on amount within each category
    - Flags transactions that deviate significantly from the norm
    """

    # Need at least 5 expenses to make any meaningful detection
    if len(expenses) < 5:
        return []

    # Loaded only when needed: they are slow to load, and the app must wake up quickly
    import pandas as pd
    from sklearn.ensemble import IsolationForest

    # Convert list of expense objects to a pandas DataFrame
    df = pd.DataFrame([{
        "id":       e.id,
        "category": e.category,
        "amount":   float(e.amount),
    } for e in expenses])

    anomaly_ids = []

    # Run Isolation Forest separately per category
    # because Rs.5000 might be normal for Electronics
    # but very unusual for Food
    for category in df["category"].unique():
        category_df = df[df["category"] == category].copy()

        # Need at least 3 records in a category to detect anomalies
        if len(category_df) < 3:
            continue

        # Reshape amount into 2D array as required by sklearn
        amounts = category_df[["amount"]]

        # contamination = how much of the data we expect to be anomalies
        # 0.1 means roughly 10% of transactions might be flagged
        model = IsolationForest(contamination=0.1, random_state=42)
        model.fit(amounts)

        # predict() returns 1 for normal, -1 for anomaly
        predictions = model.predict(amounts)
        category_df["anomaly"] = predictions

        # Collect IDs of flagged transactions
        flagged = category_df[category_df["anomaly"] == -1]["id"].tolist()
        anomaly_ids.extend(flagged)

    return anomaly_ids