import pandas as pd
import numpy as np
import os
import pickle
from sklearn.metrics.pairwise import cosine_similarity

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────

BASE    = os.path.dirname(os.path.abspath(__file__))
CLEAN   = os.path.join(BASE, "data", "cleaned")
TRAINED = os.path.join(BASE, "trained")

# ─────────────────────────────────────────────
# 1. LOAD ALL SAVED MODELS + DATA
# ─────────────────────────────────────────────

print("="*60)
print("LOADING MODELS")
print("="*60)

# --- Courses dataframe ---
courses = pd.read_csv(os.path.join(CLEAN, "courses_clean.csv"))
print(f"Courses loaded       : {len(courses)}")

# --- Ratings ---
ratings = pd.read_csv(os.path.join(CLEAN, "ratings_all.csv"))
print(f"Ratings loaded       : {len(ratings)}")

# --- Students ---
students = pd.read_csv(os.path.join(CLEAN, "students_clean.csv"))
print(f"Students loaded      : {len(students)}")

# --- Sparse matrix + maps (collaborative) ---
with open(os.path.join(CLEAN, "sparse_matrix.pkl"), 'rb') as f:
    matrix_data = pickle.load(f)

sparse_matrix  = matrix_data['sparse_matrix']
user_ids       = matrix_data['user_ids']
course_ids     = matrix_data['course_ids']
user_to_idx    = matrix_data['user_to_idx']
course_to_idx  = matrix_data['course_to_idx']
idx_to_course  = matrix_data['idx_to_course']
print(f"Sparse matrix loaded : {sparse_matrix.shape}")

# --- TF-IDF models (content) ---
with open(os.path.join(TRAINED, "tfidf_vectorizer.pkl"), 'rb') as f:
    vectorizer = pickle.load(f)

with open(os.path.join(TRAINED, "tfidf_matrix.pkl"), 'rb') as f:
    tfidf_matrix = pickle.load(f)

with open(os.path.join(TRAINED, "cosine_sim.pkl"), 'rb') as f:
    cosine_sim = pickle.load(f)

with open(os.path.join(TRAINED, "content_index.pkl"), 'rb') as f:
    content_index = pickle.load(f)

course_id_to_idx = content_index['course_id_to_idx']
id_to_name       = content_index['id_to_name']
print(f"TF-IDF matrix loaded : {tfidf_matrix.shape}")

# --- Lookup helpers ---
course_id_set    = set(courses['course_id'].tolist())
id_to_difficulty = dict(zip(courses['course_id'], courses['difficulty_num']))
id_to_rating     = dict(zip(courses['course_id'], courses['rating']))
id_to_skills     = dict(zip(courses['course_id'], courses['skills'].fillna('')))

print("\nAll models loaded successfully.")

# ─────────────────────────────────────────────
# 2. POPULARITY FALLBACK
#    used when we have zero info about a student
# ─────────────────────────────────────────────

def _popularity_scores(top_n=50):
    """
    Rank courses by:
      - number of ratings (popularity)
      - average rating (quality)
    Returns a dataframe sorted by a weighted score.
    """
    stats = (
        ratings.groupby('course_id')['rating']
        .agg(num_ratings='count', avg_rating='mean')
        .reset_index()
    )

    # Bayesian average: prevents courses with 1 perfect rating
    # from outranking courses with 500 good ratings
    # formula: (v * R + m * C) / (v + m)
    #   v = number of ratings for this course
    #   R = average rating for this course
    #   m = minimum ratings threshold (we use 10)
    #   C = global mean rating across all courses
    m = 10
    C = ratings['rating'].mean()
    stats['bayesian_score'] = (
        (stats['num_ratings'] * stats['avg_rating'] + m * C)
        / (stats['num_ratings'] + m)
    )

    stats = stats.sort_values('bayesian_score', ascending=False).head(top_n)

    # Merge with course info
    result = stats.merge(
        courses[['course_id', 'course_name', 'difficulty_num',
                 'rating', 'skills', 'description']],
        on='course_id', how='left'
    )
    result['score']  = result['bayesian_score'].round(4)
    result['source'] = 'popularity'
    return result

# ─────────────────────────────────────────────
# 3. CONTENT-BASED SCORER
# ─────────────────────────────────────────────

def _content_scores(liked_course_ids, exclude_ids=None, top_n=50):
    """
    Given a list of course_ids the student liked,
    find similar courses using cosine similarity.
    Returns scored dataframe.
    """
    exclude_ids = set(exclude_ids or [])
    all_scores  = {}

    for cid in liked_course_ids:
        if cid not in course_id_to_idx:
            continue

        idx        = course_id_to_idx[cid]
        sim_row    = cosine_sim[idx]

        for i, score in enumerate(sim_row):
            target_cid = idx_to_course.get(i)
            if target_cid is None:
                continue
            if target_cid in exclude_ids:
                continue
            if target_cid == cid:
                continue
            # Accumulate: a course recommended by multiple liked
            # courses gets a higher score
            if target_cid in all_scores:
                all_scores[target_cid] = max(
                    all_scores[target_cid], float(score)
                )
            else:
                all_scores[target_cid] = float(score)

    if not all_scores:
        return pd.DataFrame()

    result = pd.DataFrame([
        {'course_id': cid, 'score': score}
        for cid, score in all_scores.items()
    ])
    result = result.sort_values('score', ascending=False).head(top_n)
    result = result.merge(
        courses[['course_id', 'course_name', 'difficulty_num',
                 'rating', 'skills', 'description']],
        on='course_id', how='left'
    )
    result['source'] = 'content'
    return result


def _content_scores_from_interests(interests, exclude_ids=None, top_n=50):
    """
    Given interest strings, build a query vector
    and find matching courses via TF-IDF.
    """
    exclude_ids = set(exclude_ids or [])
    query_text  = ' '.join(interests).lower()
    query_vec   = vectorizer.transform([query_text])
    sim_scores  = cosine_similarity(query_vec, tfidf_matrix).flatten()

    top_idx = sim_scores.argsort()[::-1]
    results = []
    for i in top_idx:
        cid = courses.iloc[i]['course_id']
        if cid in exclude_ids:
            continue
        score = float(sim_scores[i])
        if score <= 0:
            break
        results.append({'course_id': cid, 'score': score})
        if len(results) >= top_n:
            break

    if not results:
        return pd.DataFrame()

    result = pd.DataFrame(results)
    result = result.merge(
        courses[['course_id', 'course_name', 'difficulty_num',
                 'rating', 'skills', 'description']],
        on='course_id', how='left'
    )
    result['source'] = 'content_interests'
    return result

# ─────────────────────────────────────────────
# 4. COLLABORATIVE SCORER
#    user-user similarity via sparse matrix
# ─────────────────────────────────────────────

def _collaborative_scores(user_id, exclude_ids=None, top_n=50):
    """
    Find users similar to this user (cosine similarity on rating vectors).
    Recommend courses those similar users rated highly
    that this user hasn't seen yet.
    """
    exclude_ids = set(exclude_ids or [])

    if user_id not in user_to_idx:
        return pd.DataFrame()

    user_idx    = user_to_idx[user_id]
    user_vector = sparse_matrix[user_idx]

    # Compute cosine similarity between this user and ALL other users
    # Result shape: (1, n_users)
    similarities = cosine_similarity(user_vector, sparse_matrix).flatten()

    # Get top 20 most similar users (exclude self at index 0 after sort)
    similar_user_indices = similarities.argsort()[::-1][1:21]
    similar_user_sims    = similarities[similar_user_indices]

    # Collect weighted course scores from similar users
    course_scores = {}

    for sim_user_idx, sim_score in zip(similar_user_indices, similar_user_sims):
        if sim_score <= 0:
            continue

        sim_user_id = user_ids[sim_user_idx]
        sim_ratings = ratings[ratings['user_id'] == sim_user_id]

        for _, row in sim_ratings.iterrows():
            cid   = row['course_id']
            score = float(row['rating'])

            if cid in exclude_ids:
                continue

            # Weight by similarity of the recommending user
            weighted = score * sim_score

            if cid in course_scores:
                course_scores[cid]['weighted_sum'] += weighted
                course_scores[cid]['sim_sum']      += sim_score
            else:
                course_scores[cid] = {
                    'weighted_sum': weighted,
                    'sim_sum'     : sim_score
                }

    if not course_scores:
        return pd.DataFrame()

    # Normalize: weighted average rating
    records = []
    for cid, vals in course_scores.items():
        normalized = vals['weighted_sum'] / vals['sim_sum']
        records.append({'course_id': cid, 'score': normalized})

    result = pd.DataFrame(records)
    result = result.sort_values('score', ascending=False).head(top_n)
    result = result.merge(
        courses[['course_id', 'course_name', 'difficulty_num',
                 'rating', 'skills', 'description']],
        on='course_id', how='left'
    )
    result['source'] = 'collaborative'
    return result

# ─────────────────────────────────────────────
# 5. DIFFICULTY FILTER
#    don't recommend advanced courses to beginners
# ─────────────────────────────────────────────

def _apply_difficulty_filter(df, cgpa):
    """
    Soft filter: penalize difficulty mismatch rather than hard remove.
    CGPA < 6.5  → penalize difficulty 3 (advanced)
    CGPA > 8.5  → penalize difficulty 1 (too easy)
    """
    if df.empty:
        return df

    df = df.copy()

    def difficulty_penalty(row):
        d    = row.get('difficulty_num', 2)
        base = row.get('score', 0)
        if cgpa < 6.5 and d == 3:
            return base * 0.6
        if cgpa > 8.5 and d == 1:
            return base * 0.8
        return base

    df['score'] = df.apply(difficulty_penalty, axis=1)
    return df

# ─────────────────────────────────────────────
# 6. SCORE NORMALIZER
#    put all scores on a 0–1 scale before blending
# ─────────────────────────────────────────────

def _normalize(series):
    mn, mx = series.min(), series.max()
    if mx == mn:
        return pd.Series([1.0] * len(series), index=series.index)
    return (series - mn) / (mx - mn)

# ─────────────────────────────────────────────
# 7. COLD START DETECTOR
# ─────────────────────────────────────────────

def _detect_cold_start(user_id):
    """
    Returns a dict describing how much we know about this user.

    Stages:
      'full'      → user has 5+ ratings  (use hybrid)
      'partial'   → user has 1–4 ratings  (content-heavy)
      'cold'      → user has 0 ratings    (interests or popularity)
      'unknown'   → user not in system at all
    """
    user_ratings = ratings[ratings['user_id'] == user_id]
    n = len(user_ratings)

    in_students = not students[students['student_id'] == user_id].empty

    if n >= 5:
        stage = 'full'
    elif n >= 1:
        stage = 'partial'
    elif in_students:
        stage = 'cold'
    else:
        stage = 'unknown'

    return {
        'stage'         : stage,
        'n_ratings'     : n,
        'in_students'   : in_students,
        'rated_courses' : user_ratings['course_id'].tolist() if n > 0 else []
    }

# ─────────────────────────────────────────────
# 8. THE HYBRID RECOMMENDER
#    This is the main function FastAPI will call
# ─────────────────────────────────────────────

def recommend(
    user_id,
    interests      = None,
    branch         = None,
    cgpa           = 7.0,
    top_n          = 10,
    collab_weight  = 0.6,
    content_weight = 0.4,
):
    """
    Main hybrid recommendation function.

    Parameters
    ----------
    user_id        : str   student ID (e.g. 'ANITS20240001')
    interests      : list  ['python', 'machine learning']
    branch         : str   'CSE', 'ECE', etc.
    cgpa           : float student CGPA (used for difficulty filter)
    top_n          : int   number of recommendations to return
    collab_weight  : float weight for collaborative score (default 0.6)
    content_weight : float weight for content score (default 0.4)

    Returns
    -------
    dict with keys:
      recommendations : list of dicts (course info + scores)
      strategy        : str (which path was taken)
      debug           : dict (score breakdowns)
    """
    interests   = interests or []
    status      = _detect_cold_start(user_id)
    stage       = status['stage']
    rated_ids   = status['rated_courses']

    print(f"\n{'─'*50}")
    print(f"User     : {user_id}")
    print(f"Stage    : {stage}  ({status['n_ratings']} ratings)")
    print(f"Interests: {interests}")
    print(f"CGPA     : {cgpa}")
    print(f"{'─'*50}")

    # ── STAGE: unknown ──────────────────────────────
    # User not in our system at all
    # Return pure popularity ranking
    if stage == 'unknown':
        print("Strategy: UNKNOWN USER → popularity fallback")
        pop = _popularity_scores(top_n=top_n * 2)
        pop = _apply_difficulty_filter(pop, cgpa)
        pop['score'] = _normalize(pop['score'])
        return _format_output(pop.head(top_n), strategy='popularity_fallback')

    # ── STAGE: cold ──────────────────────────────────
    # User exists but has rated nothing yet
    # Use interests if provided, else popularity
    if stage == 'cold':
        if interests:
            print("Strategy: COLD START → interest-based content")
            content = _content_scores_from_interests(
                interests, exclude_ids=rated_ids, top_n=top_n * 2
            )
            content = _apply_difficulty_filter(content, cgpa)
            if not content.empty:
                content['score'] = _normalize(content['score'])
                return _format_output(
                    content.head(top_n), strategy='cold_start_interests'
                )

        print("Strategy: COLD START → popularity fallback")
        pop = _popularity_scores(top_n=top_n * 2)
        pop = _apply_difficulty_filter(pop, cgpa)
        pop['score'] = _normalize(pop['score'])
        return _format_output(pop.head(top_n), strategy='cold_start_popularity')

    # ── STAGE: partial ────────────────────────────────
    # User has 1–4 ratings: content-heavy (70/30)
    # Not enough data for reliable collaborative filtering
    if stage == 'partial':
        print("Strategy: PARTIAL → content-heavy (70% content / 30% collab)")

        liked_ids   = (
            ratings[
                (ratings['user_id'] == user_id) &
                (ratings['rating'] >= 3.5)
            ]['course_id'].tolist()
            or rated_ids
        )

        content = _content_scores(
            liked_ids, exclude_ids=rated_ids, top_n=top_n * 3
        )
        collab  = _collaborative_scores(
            user_id, exclude_ids=rated_ids, top_n=top_n * 3
        )

        # Add interest boost on top
        if interests:
            interest_content = _content_scores_from_interests(
                interests, exclude_ids=rated_ids, top_n=top_n * 2
            )
            if not interest_content.empty:
                content = pd.concat([content, interest_content], ignore_index=True)
                content = (
                    content.groupby('course_id')
                    .agg({'score': 'max', 'course_name': 'first',
                          'difficulty_num': 'first', 'rating': 'first',
                          'skills': 'first', 'description': 'first',
                          'source': 'first'})
                    .reset_index()
                )

        return _blend(
            content, collab, cgpa,
            w_content=0.7, w_collab=0.3,
            exclude_ids=rated_ids, top_n=top_n,
            strategy='partial_content_heavy'
        )

    # ── STAGE: full ───────────────────────────────────
    # User has 5+ ratings: full hybrid (60% collab / 40% content)
    if stage == 'full':
        print("Strategy: FULL HYBRID → 60% collaborative / 40% content")

        liked_ids = (
            ratings[
                (ratings['user_id'] == user_id) &
                (ratings['rating'] >= 4.0)
            ]['course_id'].tolist()
            or rated_ids[:5]
        )

        content = _content_scores(
            liked_ids, exclude_ids=rated_ids, top_n=top_n * 3
        )
        collab  = _collaborative_scores(
            user_id, exclude_ids=rated_ids, top_n=top_n * 3
        )

        return _blend(
            content, collab, cgpa,
            w_content=content_weight,
            w_collab=collab_weight,
            exclude_ids=rated_ids,
            top_n=top_n,
            strategy='full_hybrid'
        )

# ─────────────────────────────────────────────
# 9. BLEND HELPER
#    merges content + collab scores into one ranked list
# ─────────────────────────────────────────────

def _blend(content_df, collab_df, cgpa,
           w_content, w_collab,
           exclude_ids, top_n, strategy):

    all_ids = set()
    if not content_df.empty:
        all_ids.update(content_df['course_id'].tolist())
    if not collab_df.empty:
        all_ids.update(collab_df['course_id'].tolist())

    if not all_ids:
        # Both scorers returned nothing — fall back to popularity
        print("Blend got no results — falling back to popularity")
        pop = _popularity_scores(top_n=top_n)
        pop['score'] = _normalize(pop['score'])
        return _format_output(pop, strategy='blend_fallback_popularity')

    # Build score lookup dicts
    content_lookup = {}
    if not content_df.empty:
        content_df['score'] = _normalize(content_df['score'])
        content_lookup = dict(zip(content_df['course_id'], content_df['score']))

    collab_lookup = {}
    if not collab_df.empty:
        collab_df['score'] = _normalize(collab_df['score'])
        collab_lookup = dict(zip(collab_df['course_id'], collab_df['score']))

    # Combine scores for every course seen by either scorer
    records = []
    for cid in all_ids:
        c_score = content_lookup.get(cid, 0.0)
        k_score = collab_lookup.get(cid, 0.0)
        final   = w_content * c_score + w_collab * k_score

        records.append({
            'course_id'      : cid,
            'score'          : final,
            'content_score'  : round(c_score, 4),
            'collab_score'   : round(k_score, 4),
        })

    blended = pd.DataFrame(records)

    # Attach course metadata
    blended = blended.merge(
        courses[['course_id', 'course_name', 'difficulty_num',
                 'rating', 'skills', 'description']],
        on='course_id', how='left'
    )

    # Apply difficulty filter
    blended = _apply_difficulty_filter(blended, cgpa)

    # Sort and return top N
    blended = blended.sort_values('score', ascending=False)
    blended['source'] = strategy
    return _format_output(blended.head(top_n), strategy=strategy)

# ─────────────────────────────────────────────
# 10. FORMAT OUTPUT
#     clean final structure for FastAPI to return
# ─────────────────────────────────────────────

def _format_output(df, strategy):
    if df.empty:
        return {'recommendations': [], 'strategy': strategy, 'count': 0}

    recs = []
    for _, row in df.iterrows():
        recs.append({
            'course_id'      : row.get('course_id', ''),
            'course_name'    : str(row.get('course_name', '')),
            'difficulty'     : int(row.get('difficulty_num', 2)),
            'avg_rating'     : round(float(row.get('rating', 0)), 2),
            'skills'         : str(row.get('skills', '')),
            'match_score'    : round(float(row.get('score', 0)), 4),
            'content_score'  : round(float(row.get('content_score', 0)), 4),
            'collab_score'   : round(float(row.get('collab_score', 0)), 4),
            'source'         : str(row.get('source', strategy)),
        })

    return {
        'recommendations' : recs,
        'strategy'        : strategy,
        'count'           : len(recs),
    }

# ─────────────────────────────────────────────
# 11. SAVE THE FULL RECOMMENDER
# ─────────────────────────────────────────────

def save_recommender():
    payload = {
        'courses'          : courses,
        'ratings'          : ratings,
        'students'         : students,
        'sparse_matrix'    : sparse_matrix,
        'user_ids'         : user_ids,
        'course_ids'       : course_ids,
        'user_to_idx'      : user_to_idx,
        'course_to_idx'    : course_to_idx,
        'idx_to_course'    : idx_to_course,
        'vectorizer'       : vectorizer,
        'tfidf_matrix'     : tfidf_matrix,
        'cosine_sim'       : cosine_sim,
        'content_index'    : content_index,
    }
    path = os.path.join(TRAINED, "recommender.pkl")
    with open(path, 'wb') as f:
        pickle.dump(payload, f)
    print(f"\nSaved: trained/recommender.pkl")

# ─────────────────────────────────────────────
# 12. TEST EVERYTHING
# ─────────────────────────────────────────────

if __name__ == "__main__":

    print("\n" + "="*60)
    print("TESTING HYBRID RECOMMENDER")
    print("="*60)

    # ── Test 1: Unknown user (pure popularity) ──
    print("\nTEST 1: Unknown / brand new user")
    result = recommend(
        user_id   = 'BRAND_NEW_USER_999',
        interests = [],
        cgpa      = 7.0,
        top_n     = 5,
    )
    print(f"Strategy : {result['strategy']}")
    for r in result['recommendations']:
        print(f"  {r['course_name'][:45]:45s}  score={r['match_score']:.3f}")

    # ── Test 2: Cold start with interests ──
    print("\nTEST 2: New student with interests (cold start)")
    anits_id = students['student_id'].iloc[0]
    result = recommend(
        user_id   = anits_id,
        interests = ['python', 'machine learning', 'data science'],
        cgpa      = 8.5,
        top_n     = 5,
    )
    print(f"Strategy : {result['strategy']}")
    for r in result['recommendations']:
        print(f"  {r['course_name'][:45]:45s}  score={r['match_score']:.3f}  difficulty={r['difficulty']}")

    # ── Test 3: Partial ratings user ──
    print("\nTEST 3: Student with a few ratings (partial)")
    partial_users = (
        ratings.groupby('user_id')
        .filter(lambda x: 1 <= len(x) <= 4)
        ['user_id'].unique()
    )
    if len(partial_users) > 0:
        result = recommend(
            user_id   = partial_users[0],
            interests = ['web development'],
            cgpa      = 7.2,
            top_n     = 5,
        )
        print(f"Strategy : {result['strategy']}")
        for r in result['recommendations']:
            print(f"  {r['course_name'][:45]:45s}  score={r['match_score']:.3f}")

    # ── Test 4: Full hybrid ──
    print("\nTEST 4: Student with many ratings (full hybrid)")
    full_users = (
        ratings.groupby('user_id')
        .filter(lambda x: len(x) >= 5)
        ['user_id'].unique()
    )
    if len(full_users) > 0:
        result = recommend(
            user_id   = full_users[0],
            interests = ['deep learning', 'neural networks'],
            cgpa      = 9.0,
            top_n     = 5,
        )
        print(f"Strategy : {result['strategy']}")
        for r in result['recommendations']:
            print(f"  {r['course_name'][:45]:45s}  "
                  f"collab={r['collab_score']:.3f}  "
                  f"content={r['content_score']:.3f}  "
                  f"final={r['match_score']:.3f}")

    # ── Save ──
    print("\n" + "="*60)
    print("SAVING RECOMMENDER")
    print("="*60)
    save_recommender()

    print("\n" + "="*60)
    print("HYBRID ENGINE COMPLETE")
    print("="*60)
    print("""
  Cold start stages handled:
    'unknown'  → 0 ratings, not in DB  → popularity ranking
    'cold'     → 0 ratings, in DB      → interest-based content
    'partial'  → 1–4 ratings           → 70% content / 30% collab
    'full'     → 5+ ratings            → 60% collab  / 40% content

  Saved: trained/recommender.pkl

  Next step → build model/app.py (FastAPI)
  Then wire server/routes/recommend.js to call it
    """)