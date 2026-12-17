from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def role_required(*allowed_roles):
    """Allow a view only for logged-in users whose user_type is in allowed_roles.

    Logged-out visitors are sent to the login page. Logged-in users with the
    wrong role are sent back to their own dashboard with an "Access denied" message.
    """

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if request.user.user_type not in allowed_roles:
                messages.error(request, 'Access denied.')
                return redirect('dashboard_redirect')
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def missing_profile(request, role_name):
    """Log out a user whose account has no matching profile and explain why.

    Redirecting to the dashboard instead would loop forever, because the
    dashboard sends the user straight back to the same page.
    """
    logout(request)
    messages.error(
        request,
        f'Your account has no {role_name} profile yet. Please contact the administrator.',
    )
    return redirect('login')
