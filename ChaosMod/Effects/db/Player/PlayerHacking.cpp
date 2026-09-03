/*
        Effect by DrUnderscore (James), modified
*/

#include <stdafx.h>

#include "Effects/Register/RegisterEffect.h"
#include <scripthookv/inc/enums.h>

// These should be 8 characters all uppercase.
// But there isn't anything enforcing that :^)
CHAOS_VAR const char *ROULETTE_WORDS[] = {
	"РОКСТАР!", "KILLBORG", "SPSTLNCA", "TWITCHTV", "_YARL123", "!FOLLOW!", "GTA5GTA5", "ХАОС_МОД", "ЗЛОЙИСУС",
	"ХАЦКИНГ!", "VNEGATIV", "GENARYOK", "PHOENIX!", "ALXSNAKE", "ALXKORZH", "ARIANW8T", "ARTROST1", "QQMBRRKY",
	"_D_V_A__", "JENKINS!", "DIMA1946", "_ENOTIK_", "_FALKZ22", "FLUR0Xx!", "МЕГАТРХР", "РИКРДМЛС", "GOODW1N!",
	"_INDI689", "ITSWOLND", "JACKFOLL", "KRUNCHON", "FDRPSHLK", "JYDAN911", "LIKER4IK", "_ZEN147_", "DANOOOON",
	"VINSANT!", "BOOOOSTY", "НЕ_ВИРУС", "FUUDSUU_", "LEMI4KA_", "DREAMROK", "JAMES976", "IJUDASTV", "KRAKEN29",
	"КУЛ_ХАКР", "QUI8SHOM", "ZENIGRIZ", "DURAM00N", "ПРИВ_ЧАТ", "ТОПСТРИМ",
};

CHAOS_VAR const char *WIN_PHRASES[] = {
	"Хакинг перевел Killborg",
	"Даже ребенок с этим справился",
	"Интересно, что будет если запороть взлом?",
	"В следующий раз будет интереснее!",
	"https://youtube.com/watch?v=dQw4w9WgXcQ",
	"Не волнуйся, взлом не запрограммирован на атаку твоего ПК",
	"Надо переустановить Windows",
	"Я не придумал смешную фразу",
	"Ура! Взлом успешен!",
	"Помаши мне в вебку",
	"Удаляем папку system32",
	"Вот зачем в школах нужна информатика",
	"Надеюсь было весело",
	"Это что была отсылка?",
	"Надеюсь этот эффект тебе не помешал",
	"Это сообщение придумал ChatGPT",
	"Какой у тебя необычный номер банковской карты",
	"_кРУ70й_ хХх4к3р",
	"Я вижу твою скрытую папку,я никому не расскажу",
	"Я точно НЕ УСТАНОВИЛ майнер",
	"Почему у тебя чистая история браузера?",
	"Не забывайте жать Follow",
	"Это сообщение никто не прочитает",
	"Запускаю Trojan.exe",
	"А ты можешь взломать страничку Вконтакте?",
	"Тебе лучше поменять свои пароли",
	"Отключаю антивирус",
	"Кажется у тебя видеокарта перегревается",
	"Молодец! Ни одной ошибки",
	"Хакинг вне закона! Я настучал на тебя в ФСБ",
	"Можно я с твоего ip зайду в даркнет?",
	"Сервера Twitch упали, наверное из-за тебя",
	"Нажми F4 и Alt чтобы убрать это сообщение",
	"Почему, мистер Андресон, почему? Во имя чего? Что вы делаете? Зачем вы играете?",
	"Я в Windows!",
	"Надеюсь было не слишком просто",
	"Завершение работы",
	"Давай порежем тебе скорость интернета",
	"[ Навык взлома увеличен на 1 ]",
	"Роскомнадзор знает чем ты занимаешься?",
	"Крутяк",
	"Извини, я тебя не отвлекаю?",
	"Можешь дальше играть в эту замечательную игру",
};

enum class TimerAction
{
	NONE,
	RESET,
	REMOVE,
	KILL
};

CHAOS_VAR int lives             = 0;
CHAOS_VAR int scaleform         = 0;
CHAOS_VAR int timer             = 0;
CHAOS_VAR TimerAction act       = TimerAction::NONE;
CHAOS_VAR int selectInputReturn = 0;
CHAOS_VAR bool finished         = false;

static void ScaleformPushString(const char *text)
{
	GRAPHICS::BEGIN_TEXT_COMMAND_SCALEFORM_STRING("STRING");
	HUD::ADD_TEXT_COMPONENT_SUBSTRING_PLAYER_NAME(text);
	GRAPHICS::END_TEXT_COMMAND_SCALEFORM_STRING();
}

static void ScaleformUpdateLives()
{
	GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_LIVES");
	GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_INT(lives);
	GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_INT(2);
	GRAPHICS::END_SCALEFORM_MOVIE_METHOD();
}

static void ScaleformRunProgram(int prog)
{
	GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "RUN_PROGRAM");
	GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_INT(prog);
	GRAPHICS::END_SCALEFORM_MOVIE_METHOD();
}

static void ScaleformCheckInput(int first, int second, int input)
{
	if (PAD::IS_CONTROL_JUST_PRESSED(2, first) || PAD::IS_CONTROL_JUST_PRESSED(2, second))
	{
		AUDIO::PLAY_SOUND_FRONTEND(-1, "HACKING_MOVE_CURSOR", 0, 1);
		GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_INPUT_EVENT");
		GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_INT(input);
		GRAPHICS::END_SCALEFORM_MOVIE_METHOD();
	}
}

static void ScaleformRemove()
{
	GRAPHICS::SET_SCALEFORM_MOVIE_AS_NO_LONGER_NEEDED(&scaleform);
	scaleform = 0;
	finished  = true;
}

static void ScaleformReset()
{
	GRAPHICS::CALL_SCALEFORM_MOVIE_METHOD(scaleform, "RESET_ROULETTE");
}

static void OnStart()
{
	act               = TimerAction::NONE;
	timer             = 0;
	lives             = 2;
	selectInputReturn = 0;
	finished          = false;
	PLAYER::SET_PLAYER_CONTROL(PLAYER::PLAYER_ID(), false, 0);

	scaleform = GRAPHICS::_REQUEST_SCALEFORM_MOVIE_INTERACTIVE("Hacking_PC");
	while (!GRAPHICS::HAS_SCALEFORM_MOVIE_LOADED(scaleform))
		WAIT(0);

	GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_BACKGROUND");
	GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_INT(0);
	GRAPHICS::END_SCALEFORM_MOVIE_METHOD();

	ScaleformRunProgram(4);
	ScaleformRunProgram(83);

	ScaleformUpdateLives();

	auto word = g_Random.GetRandomInt(0, sizeof(ROULETTE_WORDS) / sizeof(ROULETTE_WORDS[0]) - 1);
	GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_ROULETTE_WORD");
	ScaleformPushString(ROULETTE_WORDS[word]);
	GRAPHICS::END_SCALEFORM_MOVIE_METHOD();

	for (int i = 0; i < 8; i++)
	{
		GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_COLUMN_SPEED");
		GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_INT(i);
		GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_FLOAT(g_Random.GetRandomInt(40, 90) * 1.0f);
		GRAPHICS::END_SCALEFORM_MOVIE_METHOD();
	}

	bool breakOut = false;
	while (!breakOut)
	{
		WAIT(0);

		GRAPHICS::DRAW_SCALEFORM_MOVIE_FULLSCREEN(scaleform, 255, 255, 255, 255, 0);

		if (act == TimerAction::NONE)
		{
			ScaleformCheckInput(32, 172, 8);
			ScaleformCheckInput(33, 173, 9);
			ScaleformCheckInput(34, 174, 10);
			ScaleformCheckInput(35, 175, 11);

			if (PAD::IS_CONTROL_JUST_PRESSED(2, 201))
			{
				GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_INPUT_EVENT_SELECT");
				selectInputReturn = GRAPHICS::END_SCALEFORM_MOVIE_METHOD_RETURN_VALUE();
			}
		}

		if (selectInputReturn != 0)
		{
			if (GRAPHICS::IS_SCALEFORM_MOVIE_METHOD_RETURN_VALUE_READY(selectInputReturn))
			{
				switch (GRAPHICS::GET_SCALEFORM_MOVIE_METHOD_RETURN_VALUE_INT(selectInputReturn))
				{
				case 86: // Player succeeded in hack
				{
					timer       = MISC::GET_GAME_TIMER() + 2000;
					act         = TimerAction::REMOVE;
					auto phrase = g_Random.GetRandomInt(0, sizeof(WIN_PHRASES) / sizeof(WIN_PHRASES[0]) - 1);
					AUDIO::PLAY_SOUND_FRONTEND(-1, "HACKING_SUCCESS", 0, 1);
					GRAPHICS::BEGIN_SCALEFORM_MOVIE_METHOD(scaleform, "SET_ROULETTE_OUTCOME");
					GRAPHICS::SCALEFORM_MOVIE_METHOD_ADD_PARAM_BOOL(true);
					ScaleformPushString(WIN_PHRASES[phrase]);
					GRAPHICS::END_SCALEFORM_MOVIE_METHOD();
					break;
				}
				case 87: // Player failed one of the columns (our job to find if they completely failed)
					AUDIO::PLAY_SOUND_FRONTEND(-1, "HACKING_CLICK_BAD", 0, 1);
					if (lives-- == 0) // Out of lives
					{
						timer = MISC::GET_GAME_TIMER() + 2000;
						act   = TimerAction::KILL;
						ScaleformRemove();
						AUDIO::PLAY_PED_AMBIENT_SPEECH_NATIVE(PLAYER::PLAYER_PED_ID(), "GENERIC_CURSE_HIGH",
						                                      "SPEECH_PARAMS_FORCE_FRONTEND", 1);
					}
					else
					{
						timer = MISC::GET_GAME_TIMER() + 500;
						act   = TimerAction::RESET;
						GRAPHICS::CALL_SCALEFORM_MOVIE_METHOD(scaleform, "STOP_ROULETTE");
						ScaleformUpdateLives();
					}
					break;
				case 92: // Properly hit character
					AUDIO::PLAY_SOUND_FRONTEND(-1, "HACKING_CLICK", 0, 1);
					break;
				default:
					break;
				}

				selectInputReturn = 0;
			}
		}

		if (!IS_SCREEN_FADED_IN())
			act = TimerAction::REMOVE;

		if (act != TimerAction::NONE && MISC::GET_GAME_TIMER() >= timer)
		{
			switch (act)
			{
			case TimerAction::REMOVE:
				ScaleformRemove();
				PLAYER::SET_PLAYER_CONTROL(PLAYER::PLAYER_ID(), true, 0);
				breakOut = true;
				break;
			case TimerAction::RESET:
				ScaleformReset();
				break;
			case TimerAction::KILL:
			{
				breakOut = true;
				auto ped = PLAYER::PLAYER_PED_ID();
				if (PED::IS_PED_IN_ANY_VEHICLE(ped, false))
				{
					auto veh = PED::GET_VEHICLE_PED_IS_IN(ped, false);
					VEHICLE::EXPLODE_VEHICLE(veh, true, false);
				}
				else
				{
					auto coords = ENTITY::GET_ENTITY_COORDS(ped, true);
					FIRE::ADD_EXPLOSION(coords.x, coords.y, coords.z, ExplosionTypeStickyBomb, 500.0f, true, false,
					                    3.0f, false);
				}
				ENTITY::SET_ENTITY_HEALTH(ped, 0, 0);
				PLAYER::SET_PLAYER_CONTROL(PLAYER::PLAYER_ID(), true, 0);
			}
			break;
			case TimerAction::NONE:
			default:
				break;
			}

			timer = 0;
			act   = TimerAction::NONE;
		}
	}
}

// clang-format off
REGISTER_EFFECT(OnStart, nullptr, nullptr, 
	{
		.Name = "Realistic Hacking",
		.Id = "player_hacking"
	}
);
