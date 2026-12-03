/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.exceptionmapper;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.core.Response.Status;
import org.apache.fineract.infrastructure.core.data.ApiGlobalErrorResponse;
import org.apache.fineract.infrastructure.core.data.ApiParameterError;
import org.springframework.http.ProblemDetail;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

/**
 * Builds the response of the JAX-RS exception mappers: a {@link ProblemDetail} for requests under {@code /api/v2}, the
 * unchanged {@link ApiGlobalErrorResponse} body for all others.
 */
public final class ErrorResponses {

    static final String PROBLEM_DETAIL_PATH = "/api/v2";

    private ErrorResponses() {}

    public static Response of(final Status status, final ApiGlobalErrorResponse error) {
        if (!isProblemDetailRequest()) {
            return Response.status(status).entity(error).type(MediaType.APPLICATION_JSON).build();
        }
        return Response.status(status).entity(toProblemDetail(status, error))
                .type(org.springframework.http.MediaType.APPLICATION_PROBLEM_JSON_VALUE).build();
    }

    public static Response of(final Status status, final ApiParameterError error) {
        if (!isProblemDetailRequest()) {
            return Response.status(status).entity(error).type(MediaType.APPLICATION_JSON).build();
        }
        final ProblemDetail problem = ProblemDetail.forStatus(status.getStatusCode());
        problem.setTitle(status.getReasonPhrase());
        problem.setDetail(error.getDefaultUserMessage());
        problem.setProperty("developerMessage", error.getDeveloperMessage());
        problem.setProperty("userMessageGlobalisationCode", error.getUserMessageGlobalisationCode());
        return Response.status(status).entity(problem).type(org.springframework.http.MediaType.APPLICATION_PROBLEM_JSON_VALUE).build();
    }

    static ProblemDetail toProblemDetail(final Status status, final ApiGlobalErrorResponse error) {
        final ProblemDetail problem = ProblemDetail.forStatus(status.getStatusCode());
        problem.setTitle(status.getReasonPhrase());
        problem.setDetail(error.getDefaultUserMessage());
        problem.setProperty("developerMessage", error.getDeveloperMessage());
        problem.setProperty("userMessageGlobalisationCode", error.getUserMessageGlobalisationCode());
        problem.setProperty("errors", error.getErrors());
        return problem;
    }

    private static boolean isProblemDetailRequest() {
        if (RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes attributes) {
            final HttpServletRequest request = attributes.getRequest();
            final String path = request.getRequestURI().substring(request.getContextPath().length());
            return path.equals(PROBLEM_DETAIL_PATH) || path.startsWith(PROBLEM_DETAIL_PATH + "/");
        }
        return false;
    }
}
