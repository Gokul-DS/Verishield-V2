#define UNICODE
#define _UNICODE
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <wchar.h>

typedef struct { const wchar_t *name; const unsigned char *data; DWORD length; } Entry;
#include "payload.h"

static int failure(const wchar_t *msg) {
    MessageBoxW(NULL, msg, L"VeriShield setup", MB_ICONERROR);
    return 1;
}
int main(void) {
    wchar_t root[MAX_PATH], path[MAX_PATH];
    if (MessageBoxW(NULL, L"Install VeriShield 2.6 for this Windows account? Python 3.12 x64 is required. First launch downloads dependencies. No existing installation or vault will be overwritten.", L"VeriShield setup", MB_YESNO|MB_ICONQUESTION)!=IDYES) return 0;
    if (FAILED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, 0, root)) || wcslen(root)>150)
        return failure(L"Cannot use the local application folder. Use the portable ZIP.");
    wcscat(root,L"\\VeriShield-2.6");
    if (!CreateDirectoryW(root,NULL))
        return failure(L"Cannot create %LOCALAPPDATA%\\VeriShield-2.6. If already installed, open that folder. Setup will not overwrite it.");
    for (size_t i=0;i<sizeof(entries)/sizeof(entries[0]);i++) {
        const Entry *e=&entries[i];
        if (wcslen(root)+wcslen(e->name)+2>=MAX_PATH) return failure(L"Installation path too long.");
        swprintf(path,MAX_PATH,L"%ls\\%ls",root,e->name);
        if (!e->data) {
            if (!CreateDirectoryW(path,NULL)) goto failed;
        } else {
            HANDLE file=CreateFileW(path,GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
            if (file==INVALID_HANDLE_VALUE) goto failed;
            DWORD written=0;
            BOOL ok=WriteFile(file,e->data,e->length,&written,NULL);
            BOOL closed=CloseHandle(file);
            if (!ok || written!=e->length || !closed) goto failed;
        }
    }
    MessageBoxW(NULL,L"Installed in %LOCALAPPDATA%\\VeriShield-2.6. Open Start-VeriShield.bat to run. Create-Shortcut.bat is optional.",L"VeriShield installed",MB_OK);
    ShellExecuteW(NULL,L"open",root,NULL,NULL,SW_SHOWNORMAL);
    return 0;
failed:
    return failure(L"Setup incomplete. Remove only the new VeriShield-2.6 installation folder before retrying. Profiles are separate.");
}
