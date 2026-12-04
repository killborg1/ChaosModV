#pragma once

#include "Handle.h"
#include "Memory.h"
#include "Util/Logging.h"

#include <vector>

using DWORD64 = unsigned long long;
using WORD    = unsigned short;
using BYTE    = unsigned char;

using Hash    = unsigned long;

namespace Memory
{
	inline void SetSkyDisabled(bool state)
	{
		static BYTE *patchByte = nullptr;
		static BYTE originalByte = 0;
		static bool searched = false;

		if (!patchByte)
		{
			if (searched || !state)
				return;
			searched = true;

			Handle handle = FindPattern("E8 ? ? ? ? C6 05 ? ? ? ? ? 48 83 C4 58",
			                            "e8 ? ? ? ? c6 05 ? ? ? ? ? 48 83 c4 ? c3 90 e9 ? ? ? ? c6 05");
			if (!handle.IsValid())
			{
				LOG("[Killborg] No Sky: pattern NOT FOUND");
				return;
			}

			Handle target = handle.Into();
			if (!target.IsValid())
			{
				LOG("[Killborg] No Sky: invalid address");
				return;
			}

			BYTE *candidate = target.Get<BYTE>();
			MEMORY_BASIC_INFORMATION mbi {};
			if (!VirtualQuery(candidate, &mbi, sizeof(mbi)) || mbi.State != MEM_COMMIT
			    || (mbi.Protect & (PAGE_GUARD | PAGE_NOACCESS))
			    || !(mbi.Protect & (PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY)))
			{
				LOG("[Killborg] No Sky: target is not readable executable memory");
				return;
			}

			originalByte = *candidate;
			LOG("[Killborg] No Sky: original byte = " << static_cast<int>(originalByte));
			if (originalByte != (IsLegacy() ? 0x48 : 0x41))
			{
				LOG("[Killborg] No Sky: unexpected original byte");
				return;
			}

			patchByte = candidate;
			LOG("[Killborg] No Sky: pattern FOUND");
		}

		const BYTE desired = state ? 0xC3 : originalByte;
		if (*patchByte != desired)
			Write<BYTE>(patchByte, desired);
	}
}