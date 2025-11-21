from aiogram.fsm.state import State, StatesGroup


class AdminPanel(StatesGroup):
    """
    States for the Admin Panel.
    """
    # Main menu (no state)

    # Select User flow (Changed from Select Group)
    SelectUser = State()  # Waiting for Student ID
    UserSelected = State()  # User selected, waiting for Increase/Decrease
    IncreaseScore = State()  # Waiting for score value to add
    DecreaseScore = State()  # Waiting for score value to subtract

    # Upload News flow
    UploadNews = State()  # Waiting for photo + caption
    UploadNewsConfirm = State()  # Waiting for Yes/No confirmation


class UserPanel(StatesGroup):
    """
    States for the Normal User Panel.
    """
    # Main menu (no state)

    # Create Group flow
    CreateGroup_AwaitFirstMember = State()  # Waiting for creator's 2-line details
    CreateGroup_AwaitNewMember = State()  # Waiting for new member's 2-line details

    # Join Group flow
    JoinGroup_AwaitCode = State()  # Waiting for group code to join

    # Edit Member flow
    EditMember_AwaitDetails = State()  # Waiting for new 2-line details