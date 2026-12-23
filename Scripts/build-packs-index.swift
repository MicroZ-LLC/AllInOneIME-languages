#!/usr/bin/env swift
// Makes the signed index of the packs from entries/ and writes it, with its signature (.sig), into OUT_DIR. It is the last
// gate before the users: it checks every entry first (Scripts/entries.py), and reads the key only if all is well.
//   swift Scripts/build-packs-index.swift [--test-key KEYFILE [--entries DIR]] [--coding] OUT_DIR
//   swift Scripts/build-packs-index.swift --check [--fetch]
// Without --coding: packs.json, the input languages. With it: coding-packs.json. --check looks at both indexes with the
// public key and changes nothing (Scripts/check-index.py). --test-key signs with the key in KEYFILE, which is made if it
// is not there, and only then other entries may be given.

import CryptoKit
import Foundation

let publicKeyBase64 = "MYnQfpeOxhKUAowyQUmJU0RgCZe5/tA8oFc2YszlGQ8="
let keychainService = "allinoneime-languages-signing"
let keychainAccount = "weijianz-opc"
let scripts = URL(fileURLWithPath: #filePath).standardizedFileURL.deletingLastPathComponent()

func stop(_ message: String, _ status: Int32 = 1) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(status)
}

let usage = """
    usage: build-packs-index.swift [--test-key KEYFILE [--entries DIR]] [--coding] OUT_DIR
           build-packs-index.swift --check [--fetch]
    """

/// Runs one of the python scripts beside this one. What it says on standard error is shown.
func python(_ script: String, _ arguments: [String], output: Pipe? = nil) -> (status: Int32, output: Data) {
    let process = Process()
    process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    process.arguments = ["python3", "-B", scripts.appendingPathComponent(script).path] + arguments
    if let output { process.standardOutput = output }
    do { try process.run() } catch { stop("✗ python3 cannot be started: \(error.localizedDescription)") }
    let data = output?.fileHandleForReading.readDataToEndOfFile() ?? Data()
    process.waitUntilExit()
    return (process.terminationReason == .exit ? process.terminationStatus : 1, data)
}

var arguments = Array(CommandLine.arguments.dropFirst())
if arguments.first == "--check" {
    arguments.removeFirst()
    guard arguments.isEmpty || arguments == ["--fetch"] else { stop(usage, 2) }
    exit(python("check-index.py", arguments).status)
}
var testKeyFile: String?
if arguments.first == "--test-key", arguments.count > 1 {
    testKeyFile = arguments[1]
    arguments.removeFirst(2)
}
var entries = scripts.deletingLastPathComponent().appendingPathComponent("entries").path
if arguments.first == "--entries", arguments.count > 1 {
    guard testKeyFile != nil else { stop("✗ --entries is only for a test key: the real index is made from entries/", 2) }
    entries = arguments[1]
    arguments.removeFirst(2)
}
let coding = arguments.first == "--coding"
if coding { arguments.removeFirst() }
guard arguments.count == 1, !arguments[0].hasPrefix("-") else { stop(usage, 2) }
let out = URL(fileURLWithPath: arguments[0], isDirectory: true)
let indexName = coding ? "coding-packs.json" : "packs.json"

// What is signed is what the check has read, not the files read a second time.
let list = python("entries.py", ["list", coding ? "coding" : "packs", entries], output: Pipe())
guard list.status == 0 else { stop("✗ the entries are not in order: nothing was signed") }
guard let packs = (try? JSONSerialization.jsonObject(with: list.output)) as? [[String: Any]], !packs.isEmpty else {
    stop("✗ Scripts/entries.py gave no list: nothing was signed")
}

let privateKey: Curve25519.Signing.PrivateKey
if let testKeyFile {
    if let text = try? String(contentsOfFile: testKeyFile, encoding: .utf8),
       let raw = Data(base64Encoded: text.trimmingCharacters(in: .whitespacesAndNewlines)),
       let key = try? Curve25519.Signing.PrivateKey(rawRepresentation: raw) {
        privateKey = key
    } else {
        privateKey = Curve25519.Signing.PrivateKey()
        try! Data((privateKey.rawRepresentation.base64EncodedString() + "\n").utf8).write(to: URL(fileURLWithPath: testKeyFile))
    }
    print("test public key: \(privateKey.publicKey.rawRepresentation.base64EncodedString())")
} else {
    let security = Process()
    security.executableURL = URL(fileURLWithPath: "/usr/bin/security")
    security.arguments = ["find-generic-password", "-s", keychainService, "-a", keychainAccount, "-w"]
    let pipe = Pipe()
    security.standardOutput = pipe
    try! security.run()
    let secret = pipe.fileHandleForReading.readDataToEndOfFile()
    security.waitUntilExit()
    guard security.terminationStatus == 0,
          let raw = Data(base64Encoded: String(decoding: secret, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)),
          let key = try? Curve25519.Signing.PrivateKey(rawRepresentation: raw) else {
        stop("✗ no signing key in the keychain (service \(keychainService), account \(keychainAccount))")
    }
    guard key.publicKey.rawRepresentation.base64EncodedString() == publicKeyBase64 else {
        stop("✗ the keychain's signing key doesn't match the app's public key")
    }
    privateKey = key
}

let index: [String: Any] = ["schema": 1, "generated": ISO8601DateFormatter().string(from: Date()), "packs": packs]
var data = try! JSONSerialization.data(withJSONObject: index, options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes])
data.append(0x0A)
let signature = try! privateKey.signature(for: data)
precondition(privateKey.publicKey.isValidSignature(signature, for: data))
try! FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
try! data.write(to: out.appendingPathComponent(indexName))
try! Data((signature.base64EncodedString() + "\n").utf8).write(to: out.appendingPathComponent(indexName + ".sig"))
print("✓ \(out.path)/\(indexName): \(packs.count) pack version(s), signed into \(indexName).sig")
