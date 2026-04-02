"""
Custom ttkbootstrap theme for Parakeet Batch Transcriber.

This theme uses a neutral teal/blue palette:
- White background with black text (high contrast)
- Teal/blue highlights
- Bold, modern styling
"""

from ttkbootstrap import Style


def create_parakeet_theme():
    """Create and return a custom ttkbootstrap theme matching Parakeet branding."""

    # Parakeet color palette
    COLORS = {
        # Base colors
        'bg': '#FFFFFF',           # White background
        'fg': '#000000',           # Black text
        'border': '#E0E0E0',       # Light gray borders

        # Brand colors (teal/blue)
        'primary': '#00B4D8',      # Teal/blue
        'secondary': '#0077B6',    # Darker blue
        'accent': '#90E0EF',       # Light blue

        # Functional colors
        'success': '#06D6A0',      # Green for success
        'warning': '#FFB627',      # Yellow for warnings
        'danger': '#EF476F',       # Red for errors
        'info': '#0077B6',         # Blue for info

        # UI element colors
        'selectbg': '#E0F7FA',     # Light teal selection
        'selectfg': '#000000',     # Black selected text
        'inputbg': '#FAFAFA',      # Very light gray for inputs
        'inputfg': '#000000',      # Black input text
        'disabled': '#CCCCCC',     # Gray for disabled
        'hover': '#E0F7FA',        # Very light teal hover
    }

    # Create the theme definition
    theme_definition = {
        'type': 'light',
        'colors': {
            'primary': COLORS['primary'],
            'secondary': COLORS['secondary'],
            'success': COLORS['success'],
            'info': COLORS['info'],
            'warning': COLORS['warning'],
            'danger': COLORS['danger'],
            'light': COLORS['bg'],
            'dark': COLORS['fg'],
            'bg': COLORS['bg'],
            'fg': COLORS['fg'],
            'selectbg': COLORS['selectbg'],
            'selectfg': COLORS['selectfg'],
            'border': COLORS['border'],
            'inputfg': COLORS['inputfg'],
            'inputbg': COLORS['inputbg'],
            'active': COLORS['hover'],
        }
    }

    return 'parakeet', theme_definition


def apply_custom_styles(style_obj):
    """Apply additional custom styles to enhance the Parakeet theme.

    Args:
        style_obj: The ttkbootstrap Style object to configure
    """

    # Configure frame backgrounds
    style_obj.configure('TFrame', background='#FFFFFF')
    style_obj.configure('TLabelframe', background='#FFFFFF', bordercolor='#E0E0E0',
                       lightcolor='#E0E0E0', darkcolor='#E0E0E0')
    style_obj.configure('TLabelframe.Label', background='#FFFFFF', foreground='#000000',
                       font=('Segoe UI', 10, 'bold'))

    # Configure labels
    style_obj.configure('TLabel', background='#FFFFFF', foreground='#000000',
                       font=('Segoe UI', 10))

    # Configure buttons
    style_obj.configure('TButton', font=('Segoe UI', 10, 'bold'), borderwidth=0,
                       focuscolor='none', padding=(10, 8))

    # Primary button (teal)
    style_obj.configure('primary.TButton', background='#00B4D8', foreground='#FFFFFF')
    style_obj.map('primary.TButton',
                 background=[('active', '#20C4E8'), ('pressed', '#0094B8'), ('disabled', '#CCCCCC')],
                 foreground=[('disabled', '#888888')])

    # Success button (green)
    style_obj.configure('success.TButton', background='#06D6A0', foreground='#FFFFFF')
    style_obj.map('success.TButton',
                 background=[('active', '#26E0B0'), ('pressed', '#05C090'), ('disabled', '#CCCCCC')],
                 foreground=[('disabled', '#888888')])

    # Danger button (red)
    style_obj.configure('danger.TButton', background='#EF476F', foreground='#FFFFFF')
    style_obj.map('danger.TButton',
                 background=[('active', '#F2678F'), ('pressed', '#DC3760'), ('disabled', '#CCCCCC')],
                 foreground=[('disabled', '#888888')])

    # Info button (darker blue)
    style_obj.configure('info.TButton', background='#0077B6', foreground='#FFFFFF')
    style_obj.map('info.TButton',
                 background=[('active', '#2097D6'), ('pressed', '#006096'), ('disabled', '#CCCCCC')],
                 foreground=[('disabled', '#888888')])

    # Link-style button (for "Open config file..." in Settings footer)
    style_obj.configure('link.TButton', background='#FFFFFF', foreground='#0077B6',
                       font=('Segoe UI', 9), borderwidth=0, padding=(0, 0))
    style_obj.map('link.TButton',
                 foreground=[('active', '#00B4D8')],
                 background=[('active', '#FFFFFF')])

    # Configure entry widgets
    style_obj.configure('TEntry', fieldbackground='#FAFAFA', foreground='#000000',
                       bordercolor='#E0E0E0', lightcolor='#E0F7FA', darkcolor='#E0E0E0',
                       insertcolor='#000000')
    style_obj.map('TEntry',
                 fieldbackground=[('readonly', '#F5F5F5')],
                 bordercolor=[('focus', '#00B4D8')])

    # Configure progressbar with teal color
    style_obj.configure('TProgressbar', background='#00B4D8', troughcolor='#F0F0F0',
                       bordercolor='#E0E0E0', lightcolor='#00B4D8', darkcolor='#0077B6')

    # Info progressbar variant (striped)
    style_obj.configure('info.Striped.Horizontal.TProgressbar',
                       background='#00B4D8', troughcolor='#F0F0F0',
                       bordercolor='#E0E0E0')

    # Configure checkbuttons
    style_obj.configure('TCheckbutton', background='#FFFFFF', foreground='#000000',
                       font=('Segoe UI', 10))
    style_obj.map('TCheckbutton',
                 background=[('active', '#E0F7FA')],
                 indicatorcolor=[('selected', '#00B4D8'), ('!selected', '#FFFFFF')],
                 bordercolor=[('selected', '#00B4D8'), ('!selected', '#E0E0E0')])

    # Info checkbutton variant
    style_obj.configure('info.TCheckbutton', background='#FFFFFF', foreground='#000000')
    style_obj.map('info.TCheckbutton',
                 indicatorcolor=[('selected', '#0077B6'), ('!selected', '#FFFFFF')])

    # Configure radiobuttons (used in Settings window)
    style_obj.configure('TRadiobutton', background='#FFFFFF', foreground='#000000',
                       font=('Segoe UI', 10))
    style_obj.map('TRadiobutton',
                 background=[('active', '#E0F7FA')],
                 indicatorcolor=[('selected', '#00B4D8'), ('!selected', '#FFFFFF')],
                 bordercolor=[('selected', '#00B4D8'), ('!selected', '#E0E0E0')])

    # Configure scale widget (used in Settings window for silence threshold)
    style_obj.configure('TScale', background='#FFFFFF', troughcolor='#E0E0E0',
                       sliderlength=20)
    style_obj.map('TScale',
                 background=[('active', '#E0F7FA')])

    # Configure spinbox (used in Settings window)
    style_obj.configure('TSpinbox', fieldbackground='#FAFAFA', foreground='#000000',
                       bordercolor='#E0E0E0', insertcolor='#000000',
                       arrowcolor='#0077B6')
    style_obj.map('TSpinbox',
                 bordercolor=[('focus', '#00B4D8')],
                 fieldbackground=[('readonly', '#F5F5F5')])

    # Configure combobox
    style_obj.configure('TCombobox', fieldbackground='#FAFAFA', foreground='#000000',
                       bordercolor='#E0E0E0', arrowcolor='#0077B6')
    style_obj.map('TCombobox',
                 bordercolor=[('focus', '#00B4D8')],
                 fieldbackground=[('readonly', '#FAFAFA')])

    # Configure notebook (tabs in Settings window)
    style_obj.configure('TNotebook', background='#FFFFFF', bordercolor='#E0E0E0')
    style_obj.configure('TNotebook.Tab', background='#F5F5F5', foreground='#000000',
                       font=('Segoe UI', 10), padding=(12, 6))
    style_obj.map('TNotebook.Tab',
                 background=[('selected', '#FFFFFF'), ('active', '#E0F7FA')],
                 foreground=[('selected', '#00B4D8')])
