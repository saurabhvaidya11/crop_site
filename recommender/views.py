from django.shortcuts import render, redirect
from .models import *
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User


def home(request):
    total_users = User.objects.filter(is_staff=False).count()
    total_predictions = Predication.objects.count()
    return render(request, "recommender/home.html", locals())

def signup_view(request):
    if request.method == "POST":
        name = request.POST.get("name")
        phone = request.POST.get("phone")
        email = request.POST.get("email")
        password = request.POST.get("password")

        #basic validation:-
        if not name or not email or not phone or not password:
            messages.error(request, "Please fill all required fields.")
            return redirect("signup")
        if len(password) < 6 :
            messages.error(request, "password should be atleast 6 characters")
            return redirect("signup")
        if User.objects.filter(username=email):      
            messages.error(request, "Account already exists with this email.")
            return redirect("signup")
        user = User.objects.create_user(username=email, password=password)
        if " " in name:
            first, last = name.split(" ",1)
        else:
            first, last = name, ""
        
        user.first_name,user.last_name = first, last 
        user.save()

        UserProfile.objects.create(user=user, phone=phone)
        login(request,user)
        messages.success(request, "account created successfully")
        return redirect("predict")
    return render(request, "recommender/signup.html")

from .ml.loader import predict_one, load_bundle
from django.contrib.auth.decorators import login_required, user_passes_test
@login_required
def predict_view(request):
    feature_order = load_bundle()["feature_cols"]
    result = None
    last_data = None
    if request.method == "POST":
        data = {}
        try:
            for c in feature_order:
                data[c] = float(request.POST.get(c))
        except ValueError:
            messages.error(request, "Please enter valid numeric values.")
            return redirect("predict")
        label = predict_one(data)

        Predication.objects.create(user=request.user, **data, predicted_label = label)
        #**data -> kwargs unpaking or dictionary unpacking
        result = label
        last_data = data
        messages.success(request, f"Recommended Crop: {label}")
    return render(request, "recommender/predict.html", locals())


def logout_view(request):
    logout(request)
    messages.success(request, "Logout successfully.")
    return redirect("login")

def login_view(request):
    if request.method == "POST":
        username = request.POST.get("email")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if not user:
            messages.error(request, "invalid login creadentials")
            return redirect("login")
        login(request,user)
        messages.success(request, "logged in successfully")
        return redirect("predict")
    return render(request, "recommender/login.html")

def admin_login(request):
    if request.method == "POST":
        username = request.POST.get("email")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if not user:
            messages.error(request, "invalid login creadentials")
            return redirect("login")
        login(request,user)
        messages.success(request, "logged in successfully")
        return redirect("predict")
    return render(request, "recommender/login.html")

@login_required
def user_history_view(request):
    predictions = Predication.objects.filter(user = request.user)
    return render(request, "recommender/history.html", locals())

from django.shortcuts import get_object_or_404
@login_required
def user_delete_prediction(request, id):
    prediction = get_object_or_404(Predication, id=id, user=request.user)
    prediction.delete()
    messages.success(request, "Entry removed from history")
    return redirect("user_history")

def profile_view(request):
    profile = UserProfile.objects.get(user=request.user)
    if request.method == "POST":
        name = request.POST.get("name")
        phone = request.POST.get("phone")
        if name:
            parts = name.split(" ", 1)
            request.user.first_name = parts[0]
            request.user.last_name = parts[1] if len(parts) > 1 else ""

        profile.phone = phone
        request.user.save()
        profile.save()
        messages.success(request, "Profile updated successfully.")
            
    full_name = request.user.get_full_name()
    return render(request, "recommender/profile.html")

@login_required
def change_password(request):
    if request.method == "POST":
        current_password = request.POST.get("current_password")
        new_password = request.POST.get("new_password")
        confirm_password = request.POST.get("confirm_password")

        if not request.user.check_password(current_password):
            messages.error(request, "Current password is incorrect.")
            return redirect("change_password")
        if new_password != confirm_password:
            messages.error(request, "New password and confirm password do not match.")
            return redirect("change_password")
        if len(new_password) < 6:
            messages.error(request, "New password should be at least 6 characters long.")
            return redirect("change_password")

        request.user.set_password(new_password)
        request.user.save()
        user = authenticate(request, username=request.user.username, password=new_password)
        if not user:
           login(request,user)
        messages.success(request, "Password changed successfully.")
        return redirect("change_password")
    return render(request, "recommender/change_password.html")

def admin_login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if not user:
            messages.error(request, "invalid login creadentials")
            return redirect("admin_login")
        if not user.is_staff:
            messages.error(request, "You are not authorized to access the admin panel.")
            return redirect("admin_login")
        login(request,user)
        messages.success(request, "logged in successfully")
        return redirect("admin_dashboard")
    return render(request, "recommender/admin_login.html")

def is_staff(user):
    return user.is_authenticated and user.is_staff

from django.db.models import Count                       #aggrigator count for group by
from django.utils import timezone
import json
from datetime import timedelta                        
@user_passes_test(is_staff, login_url='admin_login')
def dashboard_view(request):
    total_users = User.objects.filter(is_staff=False).count()
    total_predictions = Predication.objects.count()

    crop_qs = Predication.objects.values('predicted_label').annotate(c = Count('predicted_label')).order_by('-c')[:10]

    crop_labels = [i['predicted_label'].title() for i in crop_qs]
    crop_counts = [i['c'] for i in crop_qs]

        # Daily predictions for the last 7 days
    today = timezone.localdate()                #6,5,4,3,2,1,0
    days = [today - timedelta(days=i) for i in range(6,-1,-1)] 

    day_labels = [d.strftime("%d %b") for d in days]      #%b:- abbreviated month name #%d:-day of month
    day_counts = [Predication.objects.filter(created_at__date = d).count() for d in days]

    #convert to json
    context = {
        "total_users": total_users,
        "total_predictions": total_predictions,
        "crop_labels_json": json.dumps(crop_labels),
        "crop_counts_json": json.dumps(crop_counts),
        "day_labels_json": json.dumps(day_labels),
        "day_counts_json": json.dumps(day_counts),
    }
    

    return render(request, "recommender/admin_dashboard.html", context)

@user_passes_test(is_staff, login_url='admin_login')
def admin_user_view(request):
    users = User.objects.filter(is_staff=False)

    return render(request, "recommender/admin_view_user.html", {"users": users})

@user_passes_test(is_staff, login_url='admin_login')
def admin_user_delete(request, id):
    user = get_object_or_404(User, id=id)
    user.delete()
    messages.success(request, "User deleted successfully.")
    return redirect("admin_user_view")

from django.utils.dateparse import parse_date
@user_passes_test(is_staff, login_url='admin_login')
def admin_view_predictions(request):
    qs = Predication.objects.select_related('user')

    crop = request.GET.get('crop')
    start = request.GET.get('start')
    end = request.GET.get('end')

    if crop:
        qs = qs.filter(predicted_label__iexact=crop)
    
    date_start = parse_date(start) if start else None
    date_end = parse_date(end) if end else None

    if date_start:
        qs = qs.filter(created_at__date__gte=date_start)
    if date_end:
        qs = qs.filter(created_at__date__lte=date_end)

    crops = Predication.objects.order_by('predicted_label').values_list('predicted_label', flat=True).distinct()
    context = {
        "qs": qs,
        "crops": crops,
        "current_crop": crop,
        "start" : start,
        "end": end,
    }
    return render(request, "recommender/admin_view_predictions.html", context)

@user_passes_test(is_staff, login_url='admin_login')
def admin_delete_prediction(request, id):
    prediction = get_object_or_404(Predication, id=id)
    prediction.delete()
    messages.success(request, "Prediction deleted successfully.")
    return redirect("admin_view_predictions")

def admin_logout_view(request):
    logout(request)
    messages.success(request, "Admin logged out successfully.")
    return redirect("admin_login")


def is_staff(user):
    return user.is_authenticated and user.is_staff
@user_passes_test(is_staff, login_url='admin_login')
def admin_change_password(request):
    if request.method == "POST":
        current_password = request.POST.get("current_password")
        new_password = request.POST.get("new_password")
        confirm_password = request.POST.get("confirm_password")

        if not request.user.check_password(current_password):
            messages.error(request, "Current password is incorrect.")
            return redirect("change_password")
        if new_password != confirm_password:
            messages.error(request, "New password and confirm password do not match.")
            return redirect("change_password")
        if len(new_password) < 6:
            messages.error(request, "New password should be at least 6 characters long.")
            return redirect("change_password")

        request.user.set_password(new_password)
        request.user.save()
        
        user = authenticate(request, username=request.user.username, password=new_password)
        if not user:
           login(request,user)
        messages.success(request, "Password changed successfully.")
        return redirect("admin_change_password")
    return render(request, "recommender/admin_change_password.html")