from flask_wtf import FlaskForm
from wtforms.validators import DataRequired, Email, Length, EqualTo
from wtforms import StringField, PasswordField, SelectField, DecimalField, SubmitField, DateTimeLocalField

class RegisterForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Повторите пароль', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Зарегистрироваться')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    submit = SubmitField('Войти')

class AccountForm(FlaskForm):
    name = StringField('Название счета', validators=[DataRequired(), Length(max=80)])
    type = SelectField('Тип', choices=[('card', 'Карта'), ('cash', 'Наличные')])
    initial_balance = DecimalField('Начальный баланс', default=0)
    submit = SubmitField('Сохранить')

class ChangePasswordForm(FlaskForm):
    old_password = PasswordField('Старый пароль', validators=[DataRequired()])
    new_password = PasswordField('Новый пароль', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Повторите новый пароль', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('Сменить пароль')

class RequestResetForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Запросить сброс пароля')

class ResetPasswordForm(FlaskForm):
    new_password = PasswordField('Новый пароль', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Повторите новый пароль', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('Сбросить пароль')

class TransactionForm(FlaskForm):
    kind = SelectField(
        'Тип операции',
        choices=[
            ('income', 'Доход'),
            ('expense', 'Расход')
        ],
        validators=[DataRequired()]
    )

    account_id = SelectField(
        'Счёт',
        coerce=int,
        validators=[DataRequired()]
    )

    category_id = SelectField(
        'Категория',
        coerce=int,
        validators=[DataRequired()]
    )

    amount = DecimalField(
        'Сумма',
        places=2,
        validators=[DataRequired()]
    )

    date = DateTimeLocalField(
        'Дата и время',
        format='%Y-%m-%dT%H:%M',
        validators=[DataRequired()]
    )

    comment = StringField('Комментарий')

    submit = SubmitField('Добавить операцию')