import Foundation
import FoundationModels

struct Request: Decodable {
    let instruction: String
    let input: String
}

@main
struct RecallModel {
    static func main() async {
        do { try await run() } catch { exit(4) }
    }
    static func run() async throws {
        let request = try JSONDecoder().decode(Request.self, from: FileHandle.standardInput.readDataToEndOfFile())
        guard SystemLanguageModel.default.availability == .available else { exit(2) }
        let session = LanguageModelSession(instructions: request.instruction)
        typealias Schema = DynamicGenerationSchema
        if request.instruction.hasPrefix("Resolve") {
            let root = Schema(name: "Citation", properties: [
                .init(name: "source", description: "Evidence number, zero for none", schema: Schema(type: Int.self))
            ])
            let schema = try GenerationSchema(root: root, dependencies: [])
            let result = try await session.respond(to: request.input, schema: schema, options: GenerationOptions(sampling: .greedy))
            FileHandle.standardOutput.write(Data(result.content.jsonString.utf8))
            return
        }
        if request.instruction.hasPrefix("Classify") || request.instruction.hasPrefix("Extract") {
            let payload = try JSONSerialization.jsonObject(with: Data(request.input.utf8),options:.fragmentsAllowed) as? [String:Any]
            let allowed = payload?["allowed fields"] as? [String] ?? []
            var fields: [Schema.Property] = []
            for key in allowed {
                let type: Schema
                switch key {
                case "mode": type = Schema(name: "TravelMode", anyOf:["train","flight"])
                case "budget","passengers": type = Schema(type:Int.self)
                default: type = Schema(type:String.self)
                }
                fields.append(.init(name:key, schema:type, isOptional:true))
            }
            if fields.isEmpty {fields.append(.init(name:"destination",schema:Schema(type:String.self),isOptional:true))}
            let root = request.instruction.hasPrefix("Classify") ?
                Schema(name: "Decision", properties: [
                    .init(name: "intent", schema: Schema(name: "Intent",anyOf: ["search","correct","details","availability","new","ambiguous","general"])),
                    .init(name: "patch",description: "Only explicitly changed slots",schema: Schema(name:"Trip",properties:fields))
                ]) : Schema(name: "Preference",properties:[
                    .init(name:"slot",schema:Schema(name:"Slot",anyOf:["departure","origin","airline","mode","seat","budget"])),
                    .init(name:"content",schema:Schema(type:String.self)),
                    .init(name:"operation",schema:Schema(name:"Operation",anyOf:["ADD","DELETE","NOOP"]))
                ])
            let schema = try GenerationSchema(root: root, dependencies: [])
            let result = try await session.respond(to: request.input, schema: schema, options: GenerationOptions(sampling:.greedy))
            FileHandle.standardOutput.write(Data(result.content.jsonString.utf8))
            return
        }
        let stream = session.streamResponse(to: request.input, options: GenerationOptions(sampling: .greedy, maximumResponseTokens: 400))
        var previous = ""
        for try await snapshot in stream {
            let text = snapshot.content
            guard text.hasPrefix(previous) else { exit(3) }
            FileHandle.standardOutput.write(Data(text.dropFirst(previous.count).utf8))
            previous = text
        }
    }
}
