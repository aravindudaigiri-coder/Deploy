import json
from datetime import date, datetime, timedelta
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Booking, Table, TimeSlot, DayOff

User = get_user_model()


class SignUpForm(UserCreationForm):
    name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Enter your full name'
            }
        )
    )

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Enter your email'
            }
        )
    )

    class Meta:
        model = User
        fields = ['username', 'name', 'email']


def get_min_guest_for_capacity(capacity):
    if capacity <= 2:
        return 1
    elif capacity <= 4:
        return 2
    elif capacity <= 6:
        return 3
    elif capacity <= 8:
        return 5
    elif capacity <= 10:
        return 7
    elif capacity <= 12:
        return 9
    return 10


class BookingForm(forms.ModelForm):
    CUSTOMER_TYPE_CHOICES = [
        ('General', 'General Dining'),
        ('Family', 'Family Section'),
        ('Banquet', 'Banquet Section'),
    ]

    customer_type = forms.ChoiceField(
        choices=CUSTOMER_TYPE_CHOICES,
        widget=forms.RadioSelect(),
        initial='General'
    )

    booking_date = forms.CharField(
        widget=forms.HiddenInput()
    )

    time_slot = forms.CharField(
        widget=forms.HiddenInput()
    )

    guest_count = forms.IntegerField(
        widget=forms.HiddenInput(),
        initial=2
    )

    table = forms.ModelChoiceField(
        queryset=Table.objects.filter(is_active=True),
        widget=forms.RadioSelect(),
        empty_label=None
    )

    class Meta:
        model = Booking
        fields = [
            'customer_type',
            'table',
            'booking_date',
            'time_slot',
            'guest_count',
            'special_requests'
        ]

        widgets = {
            'special_requests': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Any dietary restrictions...'
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        today = date.today()

        default_structure = {
            'Breakfast': [
                '08:00 AM',
                '08:30 AM',
                '09:00 AM',
                '09:30 AM',
                '10:00 AM',
                '10:30 AM'
            ],
            'Lunch': [
                '12:00 PM',
                '12:30 PM',
                '01:00 PM',
                '01:30 PM',
                '02:00 PM',
                '02:30 PM'
            ],
            'High Tea': [
                '04:00 PM',
                '04:30 PM',
                '05:00 PM',
                '05:30 PM'
            ],
            'Dinner': [
                '07:00 PM',
                '07:30 PM',
                '08:00 PM',
                '08:30 PM',
                '09:00 PM',
                '09:30 PM'
            ]
        }

        # 1. Generate strictly 4 days for the customer date selector
        self.date_cards = []

        for i in range(4):
            d = today + timedelta(days=i)

            self.date_cards.append({
                'value': d.strftime('%Y-%m-%d'),
                'day_name': d.strftime('%a').upper(),
                'day_num': d.strftime('%d'),
                'month_name': d.strftime('%b').upper(),
                'is_today': (i == 0)
            })

        if not self.initial.get('booking_date'):
            self.initial['booking_date'] = today.strftime('%Y-%m-%d')

        # 2. Meal Group Meta Information
        self.meal_group_info = {
            'Breakfast': {
                'title': 'Breakfast',
                'subtitle': '08:00 AM to 11:00 AM',
                'icon': '☕'
            },
            'Lunch': {
                'title': 'Lunch',
                'subtitle': '12:00 PM to 03:30 PM',
                'icon': '☀️'
            },
            'High Tea': {
                'title': 'High Tea',
                'subtitle': '04:00 PM to 07:00 PM',
                'icon': '🫖'
            },
            'Dinner': {
                'title': 'Dinner',
                'subtitle': '07:00 PM to 11:00 PM',
                'icon': '🌙'
            },
        }

        # 3. Find all Day Off dates for the next 4 days
        day_off_dates = set(
            DayOff.objects.filter(
                date__gte=today,
                date__lte=today + timedelta(days=3)
            ).values_list('date', flat=True)
        )

        self.day_off_dates = [
            d.strftime('%Y-%m-%d')
            for d in day_off_dates
        ]

        # 4. Build slots_dict for the next 4 days
        slots_dict = {}

        for i in range(4):
            d = today + timedelta(days=i)
            d_str = d.strftime('%Y-%m-%d')

            slots_dict[d_str] = {
                'Breakfast': [],
                'Lunch': [],
                'High Tea': [],
                'Dinner': []
            }

            # ---------------------------------------------------------
            # IMPORTANT:
            # If this date is a Day Off, do NOT create or restore slots.
            # The customer must see no available time slots.
            # ---------------------------------------------------------
            if d in day_off_dates:
                continue

            day_slots = TimeSlot.objects.filter(
                date=d,
                is_active=True
            )

            if not day_slots.exists():
                day_slots = TimeSlot.objects.filter(date=d)

            if not day_slots.exists():
                slots_dict[d_str] = {
                    'Breakfast': list(default_structure['Breakfast']),
                    'Lunch': list(default_structure['Lunch']),
                    'High Tea': list(default_structure['High Tea']),
                    'Dinner': list(default_structure['Dinner'])
                }

                for cat, labels in default_structure.items():
                    for label in labels:
                        TimeSlot.objects.get_or_create(
                            date=d,
                            meal_category=cat,
                            time_label=label,
                            defaults={'is_active': True}
                        )

            else:
                for slot in day_slots:
                    cat = str(slot.meal_category).strip()

                    matched_cat = None

                    for valid_cat in [
                        'Breakfast',
                        'Lunch',
                        'High Tea',
                        'Dinner'
                    ]:
                        if (
                            valid_cat.lower() == cat.lower()
                            or (
                                valid_cat == 'High Tea'
                                and cat.lower() in ['hightea', 'high-tea']
                            )
                        ):
                            matched_cat = valid_cat
                            break

                    if (
                        matched_cat
                        and slot.time_label not in slots_dict[d_str][matched_cat]
                    ):
                        slots_dict[d_str][matched_cat].append(
                            slot.time_label
                        )

        self.slots_json = json.dumps(slots_dict)
        self.day_off_json = json.dumps(self.day_off_dates)

        # 5. Create booked_dict with EXACT 1-Hour Datetime Buffer Math
        active_bookings = Booking.objects.exclude(
            status__in=['Cancelled', 'Completed']
        )

        booked_dict = {}

        for b in active_bookings:
            tid = str(b.table_id)

            d_str = (
                b.booking_date.strftime('%Y-%m-%d')
                if isinstance(b.booking_date, (date, datetime))
                else str(b.booking_date)
            )

            if tid not in booked_dict:
                booked_dict[tid] = {}

            if d_str not in booked_dict[tid]:
                booked_dict[tid][d_str] = []

            try:
                # Parse existing booking start time
                booking_time = datetime.strptime(
                    b.time_slot.strip(),
                    "%I:%M %p"
                ).time()

                b_start = datetime.combine(
                    b.booking_date,
                    booking_time
                )

                b_end = b_start + timedelta(hours=1)

                # Check all known slots for this date and block
                # any slot falling inside [b_start, b_end)
                if d_str in slots_dict:

                    for cat, time_labels in slots_dict[d_str].items():

                        for label in time_labels:

                            try:
                                slot_time = datetime.strptime(
                                    label.strip(),
                                    "%I:%M %p"
                                ).time()

                                slot_dt = datetime.combine(
                                    b.booking_date,
                                    slot_time
                                )

                                # If slot_dt is >= start and < end
                                if b_start <= slot_dt < b_end:

                                    if (
                                        label
                                        not in booked_dict[tid][d_str]
                                    ):
                                        booked_dict[tid][d_str].append(
                                            label
                                        )

                            except ValueError:
                                continue

            except ValueError:

                if (
                    b.time_slot
                    not in booked_dict[tid][d_str]
                ):
                    booked_dict[tid][d_str].append(
                        b.time_slot
                    )

        self.booked_json = json.dumps(booked_dict)

    def clean_booking_date(self):
        date_str = self.cleaned_data.get('booking_date')

        try:
            booking_date = date.fromisoformat(date_str)

        except (ValueError, TypeError):
            raise forms.ValidationError(
                "Please select a valid booking date."
            )

        today = date.today()
        max_date = today + timedelta(days=3)

        if booking_date < today or booking_date > max_date:
            raise forms.ValidationError(
                "Bookings are only allowed for the next 4 days."
            )

        # Prevent booking on a Day Off
        if DayOff.objects.filter(date=booking_date).exists():
            raise forms.ValidationError(
                "We are closed for the selected day. "
                "Please select another date."
            )

        return booking_date

    def clean(self):
        cleaned_data = super().clean()

        table = cleaned_data.get('table')
        customer_type = cleaned_data.get('customer_type')
        booking_date = cleaned_data.get('booking_date')
        time_slot = cleaned_data.get('time_slot')
        guest_count = cleaned_data.get('guest_count')

        # Prevent booking on a Day Off even if someone bypasses
        # the normal customer interface.
        if booking_date:
            try:
                if DayOff.objects.filter(date=booking_date).exists():
                    raise forms.ValidationError(
                        "We are closed for the selected day. "
                        "Please select another date."
                    )
            except (TypeError, ValueError):
                pass

        if not time_slot:
            self.add_error(
                'time_slot',
                "Please select an available time slot."
            )

        if table and customer_type:
            table_section = getattr(
                table.category,
                'section',
                'General'
            )

            if table_section != customer_type:
                self.add_error(
                    'table',
                    f"The selected table belongs to the "
                    f"{table_section} section, but you selected "
                    f"{customer_type}."
                )

        if table and guest_count:
            capacity = table.category.capacity
            min_guests = get_min_guest_for_capacity(capacity)

            if guest_count > capacity:
                self.add_error(
                    'guest_count',
                    f"Maximum capacity for {table.name} is "
                    f"{capacity}. Please choose a larger table."
                )

            elif guest_count < min_guests:
                self.add_error(
                    'guest_count',
                    f"A {capacity}-seat table requires at least "
                    f"{min_guests} guests. Please choose a smaller "
                    f"table or adjust your guest count."
                )

        if table and booking_date and time_slot:

            is_already_booked = Booking.objects.filter(
                table=table,
                booking_date=booking_date,
                time_slot=time_slot
            ).exclude(
                status='Cancelled'
            ).exists()

            if is_already_booked:
                raise forms.ValidationError(
                    f"Sorry, {table.name} is already booked on "
                    f"{booking_date} at {time_slot}."
                )

        return cleaned_data