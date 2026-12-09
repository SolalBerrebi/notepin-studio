// Transcription d'un fichier audio avec le modèle intégré de macOS 26 (SpeechAnalyzer).
// Compilé automatiquement par Notepin Studio au premier usage :
//   swiftc -parse-as-library -swift-version 5 -O native/AppleTranscribe.swift -o bin/apple-transcribe
// Usage : apple-transcribe <locale, ex. fr-FR> <fichier audio>
// Écrit le texte sur stdout, les messages d'état et erreurs sur stderr.

import AVFoundation
import Foundation
import Speech

struct Failure: Error, CustomStringConvertible {
    let description: String
    init(_ d: String) { description = d }
}

@main
struct AppleTranscribe {
    static func main() async {
        let args = CommandLine.arguments
        guard args.count >= 3 else {
            FileHandle.standardError.write("usage: apple-transcribe <locale> <audio>\n".data(using: .utf8)!)
            exit(2)
        }
        do {
            let text = try await transcribe(locale: Locale(identifier: args[1]), url: URL(fileURLWithPath: args[2]))
            print(text)
        } catch {
            FileHandle.standardError.write("ERREUR: \(error)\n".data(using: .utf8)!)
            exit(1)
        }
    }

    static func transcribe(locale wanted: Locale, url: URL) async throws -> String {
        guard let locale = await SpeechTranscriber.supportedLocale(equivalentTo: wanted) else {
            throw Failure("Langue non prise en charge par le modèle Apple : \(wanted.identifier)")
        }
        let transcriber = SpeechTranscriber(
            locale: locale,
            transcriptionOptions: [],
            reportingOptions: [],
            attributeOptions: []
        )

        if let request = try await AssetInventory.assetInstallationRequest(supporting: [transcriber]) {
            FileHandle.standardError.write("Installation du modèle Apple pour \(locale.identifier)…\n".data(using: .utf8)!)
            try await request.downloadAndInstall()
        }

        let file = try AVAudioFile(forReading: url)
        async let collected = try transcriber.results.reduce("") { acc, result in
            let piece = String(result.text.characters).trimmingCharacters(in: .whitespacesAndNewlines)
            if piece.isEmpty { return acc }
            return acc.isEmpty ? piece : acc + " " + piece
        }

        let analyzer = SpeechAnalyzer(modules: [transcriber])
        if let lastSample = try await analyzer.analyzeSequence(from: file) {
            try await analyzer.finalizeAndFinish(through: lastSample)
        } else {
            await analyzer.cancelAndFinishNow()
        }
        return try await collected
    }
}
