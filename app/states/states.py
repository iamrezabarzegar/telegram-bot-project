from aiogram.fsm.state import State, StatesGroup


class AdminPanel(StatesGroup):

    SelectGroup = State()
    GroupSelected = State()
    IncreaseScore = State()
    DecreaseScore = State()

    UploadNews = State()
    UploadNewsConfirm = State()


class UserPanel(StatesGroup):


    CreateGroup_AwaitFirstMember = State()
    CreateGroup_AwaitNewMember = State()

    JoinGroup_AwaitCode = State()

    EditMember_AwaitDetails = State()