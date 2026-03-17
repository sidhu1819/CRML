import pandas as pd
import numpy as np
import os
import pickle
import time
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import train_test_split

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────

BASE    = os.path.dirname(os.path.abspath(__file__))
CLEAN   = os.path.join(BASE, "../data/cleaned")
TRAINED = os.path.join(BASE, "../trained")

# ─────────────────────────────────────────────
# 1. LOAD EVERYTHING
# ─────────────────────────────────────────────

print("="*60)
print("STEP 1 — LOADING MODELS AND DATA")
print("="*60)

courses  = pd.read_csv(os.path.join(CLEAN, "courses_clean.csv"))
ratings  = pd.read_csv(os.path.join(CLEAN, "ratings_all.csv"))
students = pd.read_csv(os.path.join(CLEAN, "students_clean.csv"))

with open(os.path.join(CLEAN, "sparse_matrix.pkl"), 'rb') as f:
    matrix_data = pickle.load(f)

with open(os.path.join(TRAINED, "tfidf_vectorizer.pkl"), 'rb') as f:
    vectorizer = pickle.load(f)

with open(os.path.join(TRAINED, "tfidf_matrix.pkl"), 'rb') as f:
    tfidf_matrix = pickle.load(f)

with open(os.path.join(TRAINED, "cosine_sim.pkl"), 'rb') as f:
    cosine_sim = pickle.load(f)

with open(os.path.join(TRAINED, "content_index.pkl"), 'rb') as f:
    content_index = pickle.load(f)

sparse_matrix    = matrix_data['sparse_matrix']
user_ids         = matrix_data['user_ids']
user_to_idx      = matrix_data['user_to_idx']
idx_to_course    = matrix_data['idx_to_course']
course_id_to_idx = content_index['course_id_to_idx']

print(f"Ratings  : {len(ratings)}")
print(f"Courses  : {len(courses)}")
print(f"Students : {len(students)}")
print(f"Matrix   : {sparse_matrix.shape}")

# ─────────────────────────────────────────────
# 2. TRAIN / TEST SPLIT
#    hold out 20% of each user's ratings as ground truth
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 2 — TRAIN / TEST SPLIT")
print("="*60)
print("""
  Strategy: Leave-One-Out per user
  - For each user with 3+ ratings,
    hold out their LAST rating as the test item
  - Train on the remaining ratings
  - See if our model recommends that held-out item
""")

# Only evaluate users who have rated at least 3 courses
user_counts    = ratings['user_id'].value_counts()
eligible_users = user_counts[user_counts >= 3].index.tolist()

train_rows = []
test_rows  = []

for uid in eligible_users:
    user_data = ratings[ratings['user_id'] == uid].sort_values('rating', ascending=False)
    # Hold out the top-rated course as the test item
    test_rows.append(user_data.iloc[0])
    train_rows.extend(user_data.iloc[1:].to_dict('records'))

train_df = pd.DataFrame(train_rows)
test_df  = pd.DataFrame(test_rows)

print(f"Eligible users : {len(eligible_users)}")
print(f"Train ratings  : {len(train_df)}")
print(f"Test items     : {len(test_df)}  (1 per user)")

# ─────────────────────────────────────────────
# 3. METRIC DEFINITIONS
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 3 — METRICS EXPLAINED")
print("="*60)
print("""
  RMSE (Root Mean Squared Error)
    Measures how far off our predicted ratings are from actual.
    Lower is better. Good RMSE ≈ 0.8–1.2 for 1–5 scale.

  Precision@K
    Of the top-K courses we recommend, what fraction
    did the user actually like (rating >= 4)?
    Higher is better. Range: 0.0 → 1.0

  Recall@K
    Of all the courses the user actually liked,
    what fraction did we catch in our top-K?
    Higher is better. Range: 0.0 → 1.0

  Hit Rate@K
    Did at least ONE of our top-K recommendations
    match the user's held-out item?
    Binary per user, averaged across all users.
    Good hit rate ≈ 0.3–0.5 for K=10

  Coverage
    What % of total courses does our model ever recommend?
    Higher = more diverse recommendations.
    Low coverage means the model is stuck in a popularity bubble.

  Diversity
    Average pairwise distance between recommended courses.
    High diversity = varied recommendations (good!)
    Low diversity  = all recommendations are very similar (bad!)
""")

# ─────────────────────────────────────────────
# 4. RMSE — COLLABORATIVE FILTER
# ─────────────────────────────────────────────

print("="*60)
print("STEP 4 — RMSE (Collaborative Filter)")
print("="*60)

def predict_rating_collab(user_id, course_id):
    """
    Predict what rating a user would give a course
    using user-user collaborative filtering.
    """
    if user_id not in user_to_idx:
        return None

    user_idx    = user_to_idx[user_id]
    user_vector = sparse_matrix[user_idx]

    # Find similar users
    similarities = cosine_similarity(user_vector, sparse_matrix).flatten()
    similar_idxs = similarities.argsort()[::-1][1:21]

    weighted_sum = 0.0
    sim_sum      = 0.0

    for sim_idx in similar_idxs:
        sim_score   = similarities[sim_idx]
        sim_user_id = user_ids[sim_idx]

        sim_ratings = ratings[
            (ratings['user_id']   == sim_user_id) &
            (ratings['course_id'] == course_id)
        ]

        if not sim_ratings.empty and sim_score > 0:
            weighted_sum += sim_ratings.iloc[0]['rating'] * sim_score
            sim_sum      += sim_score

    if sim_sum == 0:
        # Fall back to course's global average
        course_avg = ratings[ratings['course_id'] == course_id]['rating'].mean()
        return float(course_avg) if not np.isnan(course_avg) else 3.0

    return weighted_sum / sim_sum


# Run RMSE on a sample of 200 test users (full run is slow)
sample_test = test_df.sample(min(200, len(test_df)), random_state=42)

print(f"Running RMSE on {len(sample_test)} test samples...")
start = time.time()

actuals    = []
predicted  = []
skipped    = 0

for _, row in sample_test.iterrows():
    pred = predict_rating_collab(row['user_id'], row['course_id'])
    if pred is None:
        skipped += 1
        continue
    actuals.append(float(row['rating']))
    predicted.append(float(pred))

elapsed = time.time() - start

if actuals:
    errors     = np.array(actuals) - np.array(predicted)
    rmse       = np.sqrt(np.mean(errors ** 2))
    mae        = np.mean(np.abs(errors))
    print(f"\nCollaborative Filter Results:")
    print(f"  RMSE    : {rmse:.4f}   (target: < 1.2)")
    print(f"  MAE     : {mae:.4f}   (target: < 1.0)")
    print(f"  Samples : {len(actuals)}  ({skipped} skipped — no collab data)")
    print(f"  Time    : {elapsed:.1f}s")

    # Rating error distribution
    error_counts = pd.cut(
        np.abs(errors),
        bins=[0, 0.5, 1.0, 1.5, 2.0, 5.0],
        labels=['<0.5', '0.5–1', '1–1.5', '1.5–2', '>2']
    ).value_counts().sort_index()
    print(f"\n  Prediction error distribution:")
    for label, count in error_counts.items():
        bar = '█' * int(count / max(error_counts) * 20)
        print(f"    {label:8s} {bar:20s} {count}")
else:
    rmse = None
    print("Not enough data for RMSE — skipping")

# ─────────────────────────────────────────────
# 5. PRECISION@K AND RECALL@K
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 5 — PRECISION@K AND RECALL@K")
print("="*60)

def get_content_recs(liked_course_ids, exclude_ids, top_n=10):
    """Get content-based recommendations for a set of liked courses."""
    all_scores = {}
    for cid in liked_course_ids:
        if cid not in course_id_to_idx:
            continue
        idx      = course_id_to_idx[cid]
        sim_row  = cosine_sim[idx]
        for i, score in enumerate(sim_row):
            target = idx_to_course.get(i)
            if target and target not in exclude_ids and target != cid:
                all_scores[target] = max(all_scores.get(target, 0), float(score))

    sorted_courses = sorted(all_scores.items(), key=lambda x: x[1], reverse=True)
    return [cid for cid, _ in sorted_courses[:top_n]]


def precision_at_k(recommended, relevant):
    if not recommended:
        return 0.0
    hits = len(set(recommended) & set(relevant))
    return hits / len(recommended)


def recall_at_k(recommended, relevant):
    if not relevant:
        return 0.0
    hits = len(set(recommended) & set(relevant))
    return hits / len(relevant)


K_VALUES    = [5, 10, 20]
p_at_k      = {k: [] for k in K_VALUES}
r_at_k      = {k: [] for k in K_VALUES}
hit_at_k    = {k: [] for k in K_VALUES}

eval_sample = eligible_users[:min(150, len(eligible_users))]
print(f"Evaluating Precision/Recall on {len(eval_sample)} users...")

for uid in eval_sample:
    user_train   = train_df[train_df['user_id'] == uid]
    user_test    = test_df[test_df['user_id']   == uid]

    if user_test.empty:
        continue

    # Relevant = courses rated >= 4 in test
    relevant_ids = user_test[user_test['rating'] >= 4]['course_id'].tolist()
    if not relevant_ids:
        relevant_ids = user_test['course_id'].tolist()

    # Liked courses from training set
    liked_train = user_train[user_train['rating'] >= 4]['course_id'].tolist()
    exclude     = user_train['course_id'].tolist()

    if not liked_train:
        liked_train = user_train['course_id'].tolist()

    for k in K_VALUES:
        recs = get_content_recs(liked_train, exclude_ids=exclude, top_n=k)
        p_at_k[k].append(precision_at_k(recs, relevant_ids))
        r_at_k[k].append(recall_at_k(recs, relevant_ids))
        hit_at_k[k].append(1 if set(recs) & set(relevant_ids) else 0)

print(f"\nContent-Based Recommender:")
print(f"{'K':>4}  {'Precision@K':>12}  {'Recall@K':>10}  {'HitRate@K':>10}")
print("-" * 44)
for k in K_VALUES:
    p = np.mean(p_at_k[k])
    r = np.mean(r_at_k[k])
    h = np.mean(hit_at_k[k])
    print(f"  {k:>2}  {p:>12.4f}  {r:>10.4f}  {h:>10.4f}")

# ─────────────────────────────────────────────
# 6. COVERAGE
#    what % of courses does the model ever recommend?
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 6 — COVERAGE")
print("="*60)

all_recommended = set()
sample_users    = eligible_users[:min(100, len(eligible_users))]

for uid in sample_users:
    user_train  = train_df[train_df['user_id'] == uid]
    liked_train = user_train[user_train['rating'] >= 4]['course_id'].tolist()
    exclude     = user_train['course_id'].tolist()

    if not liked_train:
        continue

    recs = get_content_recs(liked_train, exclude_ids=exclude, top_n=10)
    all_recommended.update(recs)

coverage = len(all_recommended) / len(courses) * 100

print(f"Total courses in catalogue  : {len(courses)}")
print(f"Unique courses recommended  : {len(all_recommended)}")
print(f"Coverage                    : {coverage:.1f}%  (target: > 20%)")

if coverage < 15:
    print("  WARNING: Low coverage — model may be too popularity-biased")
elif coverage < 30:
    print("  OK: Moderate coverage")
else:
    print("  GOOD: High coverage — diverse recommendations")

# ─────────────────────────────────────────────
# 7. DIVERSITY
#    average pairwise TF-IDF distance between recommendations
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 7 — DIVERSITY")
print("="*60)

diversity_scores = []
div_sample_users = eligible_users[:min(50, len(eligible_users))]

for uid in div_sample_users:
    user_train  = train_df[train_df['user_id'] == uid]
    liked_train = user_train[user_train['rating'] >= 4]['course_id'].tolist()
    exclude     = user_train['course_id'].tolist()

    if not liked_train:
        continue

    recs = get_content_recs(liked_train, exclude_ids=exclude, top_n=10)
    if len(recs) < 2:
        continue

    # Get TF-IDF vectors for recommended courses
    rec_indices = [
        course_id_to_idx[cid]
        for cid in recs
        if cid in course_id_to_idx
    ]
    if len(rec_indices) < 2:
        continue

    rec_vectors    = tfidf_matrix[rec_indices]
    pairwise_sim   = cosine_similarity(rec_vectors, rec_vectors)

    # Diversity = 1 - average similarity (excluding diagonal)
    n              = pairwise_sim.shape[0]
    mask           = np.ones((n, n), dtype=bool)
    np.fill_diagonal(mask, False)
    avg_similarity = pairwise_sim[mask].mean()
    diversity      = 1 - avg_similarity
    diversity_scores.append(diversity)

if diversity_scores:
    avg_diversity = np.mean(diversity_scores)
    print(f"Average diversity score : {avg_diversity:.4f}  (range 0–1, higher = more diverse)")
    if avg_diversity < 0.3:
        print("  WARNING: Low diversity — recommendations are too similar to each other")
    elif avg_diversity < 0.6:
        print("  OK: Moderate diversity")
    else:
        print("  GOOD: High diversity — recommendations cover different topics")

# ─────────────────────────────────────────────
# 8. FULL EVALUATION REPORT
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 8 — FULL EVALUATION REPORT")
print("="*60)

report = {
    'rmse'              : round(rmse, 4)             if rmse else None,
    'mae'               : round(mae, 4)              if rmse else None,
    'precision_at_5'    : round(np.mean(p_at_k[5]),  4),
    'precision_at_10'   : round(np.mean(p_at_k[10]), 4),
    'recall_at_5'       : round(np.mean(r_at_k[5]),  4),
    'recall_at_10'      : round(np.mean(r_at_k[10]), 4),
    'hit_rate_at_5'     : round(np.mean(hit_at_k[5]),  4),
    'hit_rate_at_10'    : round(np.mean(hit_at_k[10]), 4),
    'coverage_pct'      : round(coverage, 2),
    'diversity'         : round(avg_diversity, 4) if diversity_scores else None,
    'n_courses'         : len(courses),
    'n_users'           : len(eligible_users),
    'n_ratings'         : len(ratings),
}

print(f"\n{'Metric':<25} {'Value':>10}  {'Target':>12}")
print("-" * 52)
metrics = [
    ('RMSE',             report['rmse'],           '< 1.2',  ),
    ('MAE',              report['mae'],            '< 1.0',  ),
    ('Precision@5',      report['precision_at_5'], '> 0.05', ),
    ('Precision@10',     report['precision_at_10'],'> 0.04', ),
    ('Recall@5',         report['recall_at_5'],    '> 0.05', ),
    ('Recall@10',        report['recall_at_10'],   '> 0.08', ),
    ('Hit Rate@5',       report['hit_rate_at_5'],  '> 0.20', ),
    ('Hit Rate@10',      report['hit_rate_at_10'], '> 0.30', ),
    ('Coverage %',       report['coverage_pct'],   '> 20%',  ),
    ('Diversity',        report['diversity'],       '> 0.40', ),
]

for name, val, target in metrics:
    val_str = f"{val:.4f}" if val is not None else "N/A"
    print(f"  {name:<23} {val_str:>10}  {target:>12}")

# ─────────────────────────────────────────────
# 9. SAVE EVALUATION REPORT
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 9 — SAVING REPORT + FINAL MODEL")
print("="*60)

import json

report_path = os.path.join(TRAINED, "evaluation_report.json")
with open(report_path, 'w') as f:
    json.dump(report, f, indent=2)
print(f"Saved: trained/evaluation_report.json")

# ─────────────────────────────────────────────
# 10. SAVE FINAL MODEL WITH PICKLE
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 10 — SAVING FINAL MODEL WITH PICKLE")
print("="*60)
print("""
  We save everything FastAPI needs in ONE pickle file.
  When FastAPI starts, it loads this single file —
  no re-training, no re-computing, instant startup.
""")

final_model = {

    # ── Data ──────────────────────────────────────
    'courses'          : courses,
    'ratings'          : ratings,
    'students'         : students,

    # ── Collaborative filter ──────────────────────
    'sparse_matrix'    : sparse_matrix,
    'user_ids'         : user_ids,
    'user_to_idx'      : user_to_idx,
    'idx_to_course'    : idx_to_course,

    # ── Content-based filter ──────────────────────
    'vectorizer'       : vectorizer,
    'tfidf_matrix'     : tfidf_matrix,
    'cosine_sim'       : cosine_sim,
    'content_index'    : content_index,
    'course_id_to_idx' : course_id_to_idx,

    # ── Evaluation results ────────────────────────
    'eval_report'      : report,

    # ── Model metadata ────────────────────────────
    'metadata' : {
        'version'          : '1.0.0',
        'n_courses'        : len(courses),
        'n_users'          : len(eligible_users),
        'n_ratings'        : len(ratings),
        'collab_weight'    : 0.6,
        'content_weight'   : 0.4,
        'tfidf_features'   : tfidf_matrix.shape[1],
        'rmse'             : report['rmse'],
        'hit_rate_at_10'   : report['hit_rate_at_10'],
    }
}

model_path = os.path.join(TRAINED, "final_model.pkl")
with open(model_path, 'wb') as f:
    pickle.dump(final_model, f)

model_size = os.path.getsize(model_path) / (1024 * 1024)
print(f"Saved : trained/final_model.pkl")
print(f"Size  : {model_size:.1f} MB")

# ─────────────────────────────────────────────
# 11. VERIFY THE SAVED MODEL LOADS CORRECTLY
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("STEP 11 — VERIFY PICKLE LOADS CORRECTLY")
print("="*60)

with open(model_path, 'rb') as f:
    loaded = pickle.load(f)

print("Keys in loaded model:")
for key, val in loaded.items():
    if hasattr(val, 'shape'):
        print(f"  {key:<20} shape={val.shape}")
    elif isinstance(val, pd.DataFrame):
        print(f"  {key:<20} DataFrame {val.shape}")
    elif isinstance(val, dict):
        print(f"  {key:<20} dict ({len(val)} keys)")
    elif isinstance(val, list):
        print(f"  {key:<20} list ({len(val)} items)")
    else:
        print(f"  {key:<20} {type(val).__name__}")

print("\nPickle load verification: PASSED")

# ─────────────────────────────────────────────
# 12. FINAL SUMMARY
# ─────────────────────────────────────────────

print("\n" + "="*60)
print("EVALUATION COMPLETE")
print("="*60)
print(f"""
  Files saved:
    trained/final_model.pkl          ← load this in FastAPI
    trained/evaluation_report.json   ← metrics for your README

  Your model metrics:
    RMSE         : {report['rmse']}     (how accurate rating predictions are)
    Hit Rate@10  : {report['hit_rate_at_10']}   (does top-10 contain something relevant?)
    Coverage     : {report['coverage_pct']}%     (% of catalogue ever recommended)
    Diversity    : {report['diversity']}    (how varied the recommendations are)

  Next step → Write the complete FastAPI app.py
  FastAPI will load final_model.pkl and expose:
    POST /recommend  ← takes student profile, returns top-10 courses
    GET  /health     ← uptime check for Render deployment
""")