#include <windows.h>
#include <iostream>
#include <string>
#include <vector>

std::wstring GetModuleDir() {
    std::vector<wchar_t> buffer(MAX_PATH);
    while (true) {
        DWORD size = GetModuleFileNameW(NULL, buffer.data(), (DWORD)buffer.size());
        if (size == 0) return L"";
        if (size < buffer.size()) {
            std::wstring path(buffer.data(), size);
            size_t last_slash = path.find_last_of(L"\\/");
            if (last_slash != std::wstring::npos) {
                return path.substr(0, last_slash);
            }
            return path;
        }
        buffer.resize(buffer.size() * 2);
    }
}

int main() {
    std::wstring work_dir = GetModuleDir();
    if (work_dir.empty()) {
        return 1;
    }
    
    // Set Playwright browsers path to local bundled folder
    SetEnvironmentVariableW(L"PLAYWRIGHT_BROWSERS_PATH", L".\\playwright_browsers");
    
    // Check if .venv\Scripts\python.exe exists. If so, use it to run natively. Otherwise, fallback to python_embed\python.exe
    std::wstring python_exe = L".\\python_embed\\python.exe";
    DWORD attrib = GetFileAttributesW(L".\\.venv\\Scripts\\python.exe");
    if (attrib != INVALID_FILE_ATTRIBUTES && !(attrib & FILE_ATTRIBUTE_DIRECTORY)) {
        python_exe = L".\\.venv\\Scripts\\python.exe";
    }
    
    std::wstring cmd = L"cmd.exe /c \"" + python_exe + L" -m streamlit run dashboard\\app.py\"";
    
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));
    
    // Run child process in the project workspace directory
    if (!CreateProcessW(
        NULL,               // No module name
        &cmd[0],            // Command line command
        NULL,               // Process handle not inheritable
        NULL,               // Thread handle not inheritable
        FALSE,              // Set handle inheritance to FALSE
        0,                  // No creation flags
        NULL,               // Use parent's environment block
        work_dir.c_str(),   // Use executable's folder as Cwd
        &si,                // Pointer to STARTUPINFO
        &pi                 // Pointer to PROCESS_INFORMATION
    )) {
        MessageBoxW(
            NULL, 
            L"Failed to launch Ohio DPS CRM Dashboard. Make sure .venv virtual environment is present in the project directory.", 
            L"Dashboard Launch Error", 
            MB_OK | MB_ICONERROR
        );
        return 1;
    }
    
    // Close handles to child process
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    
    return 0;
}
