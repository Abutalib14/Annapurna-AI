from flask import flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app import db
from app.auth.permissions import roles_required
from app.feedback import feedback
from app.feedback.forms import FeedbackForm, FeedbackReviewForm
from app.models import UserFeedback


@feedback.route('/feedback', methods=['GET', 'POST'])
@login_required
def submit_feedback():
    form = FeedbackForm()
    if form.validate_on_submit():
        if form.kind.data == 'review' and not form.rating.data:
            form.rating.errors.append('Choose a rating to submit a review.')
        else:
            entry = UserFeedback(
                submitted_by_id=current_user.id,
                kind=form.kind.data,
                subject=form.subject.data.strip(),
                message=form.message.data.strip(),
                rating=int(form.rating.data) if form.rating.data else None,
            )
            db.session.add(entry)
            db.session.commit()
            flash('Thank you. Your message has been sent to the team.', 'success')
            return redirect(url_for('feedback.submit_feedback'))

    submissions = UserFeedback.query.filter_by(
        submitted_by_id=current_user.id,
    ).order_by(UserFeedback.created_at.desc()).limit(30).all()
    return render_template(
        'feedback/submit.html',
        form=form,
        submissions=submissions,
    )


@feedback.route('/feedback/review')
@login_required
@roles_required('admin')
def review_queue():
    entries = UserFeedback.query.order_by(
        UserFeedback.created_at.desc(),
    ).all()
    forms_by_id = {}
    for entry in entries:
        form = FeedbackReviewForm()
        form.status.data = entry.status
        form.staff_response.data = entry.staff_response
        forms_by_id[entry.id] = form
    return render_template(
        'feedback/review.html',
        entries=entries,
        forms_by_id=forms_by_id,
    )


@feedback.route('/feedback/<int:entry_id>/review', methods=['POST'])
@login_required
@roles_required('admin')
def update_review(entry_id):
    entry = db.get_or_404(UserFeedback, entry_id)
    form = FeedbackReviewForm()
    if not form.validate_on_submit():
        flash('The review was not saved. Check the status and response fields.', 'danger')
    else:
        entry.status = form.status.data
        entry.staff_response = (form.staff_response.data or '').strip()
        db.session.commit()
        flash('Feedback review saved.', 'success')
    return redirect(url_for('feedback.review_queue'))


@feedback.route('/food-safety')
@login_required
def food_safety():
    return render_template('feedback/food_safety.html')
