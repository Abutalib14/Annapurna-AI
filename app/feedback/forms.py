from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class FeedbackForm(FlaskForm):
    kind = SelectField(
        'What would you like to share?',
        choices=[
            ('feedback', 'Feedback'),
            ('complaint', 'Complaint'),
            ('review', 'Review'),
        ],
        validators=[DataRequired()],
    )
    subject = StringField(
        'Subject',
        validators=[DataRequired(), Length(min=4, max=120)],
    )
    rating = SelectField(
        'Your rating',
        choices=[
            ('', 'Choose a rating'),
            ('1', '1 - Needs improvement'),
            ('2', '2 - Fair'),
            ('3', '3 - Good'),
            ('4', '4 - Very good'),
            ('5', '5 - Excellent'),
        ],
        validators=[Optional()],
    )
    message = TextAreaField(
        'Tell us more',
        validators=[DataRequired(), Length(min=10, max=4000)],
    )
    submit = SubmitField('Send to the team')


class FeedbackReviewForm(FlaskForm):
    status = SelectField(
        'Review status',
        choices=[
            ('new', 'New'),
            ('in_review', 'In review'),
            ('resolved', 'Resolved'),
        ],
        validators=[DataRequired()],
    )
    staff_response = TextAreaField(
        'Response for the user',
        validators=[Optional(), Length(max=2000)],
    )
    submit = SubmitField('Save review')
